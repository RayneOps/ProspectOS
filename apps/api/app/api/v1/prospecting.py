from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.core.permissions import MANAGE_PROSPECTING
from app.db.session import get_db
from app.models.enums import LeadStatus
from app.models.intelligence import IcpDefinition
from app.models.prospecting import Company, Contact, Lead, LeadList, LeadListMember
from app.schemas.prospecting import (
    CompanyIn, CompanyOut, ContactIn, ContactOut, DiscoverIn, DiscoverOut, LeadIn, LeadOut, ListIn,
    ListMembersIn, ListOut, RegistryCandidate, RegistrySearchIn,
)
from app.services import people as people_svc
from app.services import providers as prov

router = APIRouter(prefix="/prospecting", tags=["prospecting"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _own(q, model, ctx: AuthContext):
    return q.filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


def _company(db: Session, ctx: AuthContext, company_id: uuid.UUID) -> Company:
    row = _own(db.query(Company), Company, ctx).filter(Company.id == company_id).first()
    if row is None:
        raise NotFoundError("Company not found")
    return row


def _upsert_contacts(db: Session, ctx: AuthContext, company: Company,
                     items: list[prov.NormalizedContact]) -> tuple[list[Contact], int]:
    """Deduplicate by email within the workspace and within the batch. Existing rows are left untouched."""
    added: list[Contact] = []
    existing = 0
    seen: set[str] = set()
    for item in items:
        normalized = item.email.strip().lower() if item.email else None
        if normalized and (
            normalized in seen
            or _own(db.query(Contact), Contact, ctx).filter(Contact.email_normalized == normalized).first()
        ):
            existing += 1
            continue
        if normalized:
            seen.add(normalized)
        contact = Contact(
            account_id=ctx.account.id, workspace_id=ctx.workspace.id, company_id=company.id, full_name=item.full_name,
            first_name=item.first_name, last_name=item.last_name, title=item.title, seniority=item.seniority,
            department=item.department, email=item.email, email_normalized=normalized, linkedin_url=item.linkedin_url,
            phone=item.phone, source_provider=item.source_provider, source_url=item.source_url,
            data_freshness_at=_now(), raw_data=item.raw,
        )
        db.add(contact)
        added.append(contact)
    db.flush()
    return added, existing


@router.get("/providers")
def providers(ctx: AuthContext = Depends(get_auth_context)) -> list[dict]:
    return prov.provider_status()


@router.get("/companies", response_model=list[CompanyOut])
def list_companies(q: str | None = Query(default=None, max_length=100), limit: int = Query(default=50, le=200),
                   ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    query = _own(db.query(Company), Company, ctx)
    if q:
        query = query.filter(Company.name.ilike(f"%{q}%"))
    return query.order_by(Company.created_at.desc()).limit(limit).all()


@router.post("/companies", status_code=201, response_model=CompanyOut)
def add_company(body: CompanyIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)):
    domain = prov.normalise_domain(body.domain or "")
    if not domain and not body.name:
        raise ValidationAppError("Enter a company name or a website", code="invalid_company")
    if domain and _own(db.query(Company), Company, ctx).filter(Company.domain_normalized == domain).first():
        raise ConflictError("This company is already in your workspace", code="company_exists")
    company = Company(
        account_id=ctx.account.id, workspace_id=ctx.workspace.id, name=(body.name or domain or "").strip(),
        domain_normalized=domain, website_url=f"https://{domain}" if domain else None, description=body.description,
        country=body.country, industry=body.industry, employee_range=body.employee_range, source_provider=body.source_provider, source_ref=body.source_ref,
        source_url=body.source_url, data_freshness_at=_now(),
    )
    db.add(company)
    db.commit()
    return company


@router.post("/companies/search", response_model=list[RegistryCandidate])
def registry_search(body: RegistrySearchIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING))):
    """Search UK Companies House. Results are candidates only: nothing is saved until the user adds one."""
    return [RegistryCandidate(name=c.name, country=c.country, description=c.description,
                              source_provider=c.source_provider, source_ref=c.source_ref, source_url=c.source_url)
            for c in prov.companies_house_search(body.query)]


@router.post("/companies/{company_id}/discover", response_model=DiscoverOut)
def discover(company_id: uuid.UUID, body: DiscoverIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
             db: Session = Depends(get_db)) -> DiscoverOut:
    company = _company(db, ctx, company_id)
    if not company.domain_normalized:
        raise ValidationAppError("This company has no website to look up", code="no_domain")
    if body.provider == "website_public":
        details, contacts = prov.website_public_discover(company.domain_normalized)
        company.description = company.description or details.description
        company.linkedin_url = company.linkedin_url or details.linkedin_url
        company.data_freshness_at = _now()
    else:
        contacts = prov.hunter_domain_search(company.domain_normalized)
    counts = people_svc.upsert_many(db, account_id=ctx.account.id, workspace_id=ctx.workspace.id, company=company, items=contacts)
    db.commit()
    return DiscoverOut(provider=body.provider, contacts_added=counts["created"],
                       contacts_existing=counts["existing"] + counts["enriched"] + counts["conflict"] + counts["suppressed"],
                       company=CompanyOut.model_validate(company))


@router.get("/contacts", response_model=list[ContactOut])
def list_contacts(company_id: uuid.UUID | None = None, limit: int = Query(default=100, le=500),
                  ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    q = _own(db.query(Contact), Contact, ctx)
    if company_id:
        q = q.filter(Contact.company_id == company_id)
    return q.order_by(Contact.created_at.desc()).limit(limit).all()


@router.post("/contacts", status_code=201, response_model=ContactOut)
def add_contact(body: ContactIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)):
    company = _company(db, ctx, body.company_id)
    email = (body.email or "").strip().lower() or None
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        raise ValidationAppError("That email address does not look valid", code="invalid_email")
    contact, outcome = people_svc.upsert_contact(
        db, account_id=ctx.account.id, workspace_id=ctx.workspace.id, company=company,
        item=prov.NormalizedContact(full_name=body.full_name.strip(), email=email, title=body.title,
                                    linkedin_url=body.linkedin_url, source_provider="manual"))
    if outcome == "suppressed":
        raise ConflictError("That address is on your do-not-contact list", code="suppressed")
    if outcome != "created" or contact is None:
        db.rollback()
        raise ConflictError("This person already exists for that company", code="contact_exists")
    db.commit()
    return contact


def _lead_out(lead: Lead, contact: Contact, company: Company) -> LeadOut:
    return LeadOut(id=lead.id, status=lead.status.value, score=float(lead.score) if lead.score is not None else None,
                   icp_id=lead.icp_id, contact=ContactOut.model_validate(contact), company=CompanyOut.model_validate(company),
                   created_at=lead.created_at)


@router.get("/leads", response_model=list[LeadOut])
def list_leads(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[LeadOut]:
    rows = (db.query(Lead, Contact, Company).join(Contact, Lead.contact_id == Contact.id).join(Company, Lead.company_id == Company.id)
            .filter(Lead.account_id == ctx.account.id, Lead.workspace_id == ctx.workspace.id)
            .order_by(Lead.created_at.desc()).limit(300).all())
    return [_lead_out(*r) for r in rows]


@router.post("/leads", status_code=201, response_model=LeadOut)
def add_lead(body: LeadIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> LeadOut:
    contact = _own(db.query(Contact), Contact, ctx).filter(Contact.id == body.contact_id).first()
    if contact is None:
        raise NotFoundError("Contact not found")
    if body.icp_id and not _own(db.query(IcpDefinition), IcpDefinition, ctx).filter(IcpDefinition.id == body.icp_id).first():
        raise NotFoundError("ICP not found")
    if _own(db.query(Lead), Lead, ctx).filter(Lead.contact_id == contact.id).first():
        raise ConflictError("This contact is already a lead", code="lead_exists")
    lead = Lead(account_id=ctx.account.id, workspace_id=ctx.workspace.id, contact_id=contact.id, company_id=contact.company_id,
                icp_id=body.icp_id, status=LeadStatus.NEW, source_provider=contact.source_provider, owner_user_id=ctx.user.id)
    db.add(lead)
    db.commit()
    company = db.get(Company, contact.company_id)
    return _lead_out(lead, contact, company)


@router.get("/lists", response_model=list[ListOut])
def list_lists(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[ListOut]:
    rows = _own(db.query(LeadList), LeadList, ctx).order_by(LeadList.created_at.desc()).all()
    counts = dict(db.query(LeadListMember.lead_list_id, func.count()).filter(
        LeadListMember.lead_list_id.in_([r.id for r in rows] or [uuid.uuid4()])).group_by(LeadListMember.lead_list_id).all())
    return [ListOut(id=r.id, name=r.name, description=r.description, member_count=counts.get(r.id, 0), created_at=r.created_at) for r in rows]


@router.post("/lists", status_code=201, response_model=ListOut)
def create_list(body: ListIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> ListOut:
    row = LeadList(account_id=ctx.account.id, workspace_id=ctx.workspace.id, name=body.name.strip(),
                   description=body.description, created_by_user_id=ctx.user.id)
    db.add(row)
    db.commit()
    return ListOut(id=row.id, name=row.name, description=row.description, member_count=0, created_at=row.created_at)


@router.post("/lists/{list_id}/members", response_model=ListOut)
def add_members(list_id: uuid.UUID, body: ListMembersIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                db: Session = Depends(get_db)) -> ListOut:
    row = _own(db.query(LeadList), LeadList, ctx).filter(LeadList.id == list_id).first()
    if row is None:
        raise NotFoundError("List not found")
    valid = {r[0] for r in _own(db.query(Lead.id), Lead, ctx).filter(Lead.id.in_(body.lead_ids)).all()}
    have = {r[0] for r in db.query(LeadListMember.lead_id).filter(LeadListMember.lead_list_id == row.id).all()}
    for lead_id in valid - have:
        db.add(LeadListMember(lead_list_id=row.id, lead_id=lead_id, added_by_user_id=ctx.user.id))
    db.commit()
    count = db.query(func.count()).select_from(LeadListMember).filter(LeadListMember.lead_list_id == row.id).scalar() or 0
    return ListOut(id=row.id, name=row.name, description=row.description, member_count=count, created_at=row.created_at)

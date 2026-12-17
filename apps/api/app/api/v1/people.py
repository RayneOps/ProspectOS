from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.business import _run_out
from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import NotFoundError
from app.core.permissions import MANAGE_PROSPECTING
from app.db.session import get_db
from app.models.enums import ResearchType, RunStatus
from app.models.intelligence import ResearchRun
from app.models.prospecting import Company, Contact
from app.schemas.business import ResearchRunOut
from app.schemas.people import CsvContacts, CsvPreview, DiscoverPeople, PeoplePage, PersonOut, ResolveConflict, Suppress
from app.services import people as svc
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action

router = APIRouter(prefix="/people", tags=["people"])
_RANK = {"strong": 0, "partial": 1, "weak": 2, "unclear": 3}


def _out(c: Contact, company_name: str, targets: list[str]) -> PersonOut:
    relevance, reason = svc.role_relevance(c.title, targets)
    return PersonOut(
        id=c.id, company_id=c.company_id, company_name=company_name, full_name=c.full_name, title=c.title,
        seniority=c.seniority, function=c.department, email=c.email, email_state=svc.effective_email_state(c),
        is_generic_address=bool((c.raw_data or {}).get("generic")), linkedin_url=c.linkedin_url,
        source_provider=c.source_provider, source_url=c.source_url, data_freshness_at=c.data_freshness_at,
        provenance=c.field_provenance or {}, association=c.association or [], conflicts=c.conflicts or [],
        role_relevance=relevance, role_relevance_reason=reason, suppressed=c.suppressed_at is not None,
        suppression_reason=c.suppression_reason, notes=c.notes, tags=[str(t) for t in (c.tags or [])])


@router.get("", response_model=PeoplePage)
def list_people(
    company_id: uuid.UUID | None = None, q: str | None = Query(default=None, max_length=100),
    email_state: str | None = Query(default=None, pattern="^(verified|publicly_listed|provider_unverified|inferred|unknown|conflicting|outdated)$"),
    seniority: str | None = Query(default=None, max_length=24), function: str | None = Query(default=None, max_length=24),
    relevance: str | None = Query(default=None, pattern="^(strong|partial|weak|unclear)$"),
    icp_id: uuid.UUID | None = None, target_roles: str | None = Query(default=None, max_length=400),
    include_suppressed: bool = False, page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db),
) -> PeoplePage:
    targets = [t.strip() for t in (target_roles or "").split(",") if t.strip()][:20]
    if icp_id and not targets:
        targets = svc.targets_from_icp(db, ctx, icp_id)
    query = (db.query(Contact, Company.name).join(Company, Company.id == Contact.company_id)
             .filter(Contact.account_id == ctx.account.id, Contact.workspace_id == ctx.workspace.id))
    if not include_suppressed:
        query = query.filter(Contact.suppressed_at.is_(None))
    if company_id:
        query = query.filter(Contact.company_id == company_id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Contact.full_name.ilike(like), Contact.title.ilike(like), Contact.email.ilike(like)))
    if seniority:
        query = query.filter(Contact.seniority == seniority)
    if function:
        query = query.filter(Contact.department == function)
    if email_state == "outdated":
        query = query.filter(Contact.email.isnot(None), Contact.email_state != "conflicting",
                             Contact.data_freshness_at < datetime.now(timezone.utc) - svc.STALE_AFTER)
    elif email_state:
        query = query.filter(Contact.email_state == email_state)
        if email_state != "conflicting":
            query = query.filter(or_(Contact.email.is_(None), Contact.data_freshness_at >= datetime.now(timezone.utc) - svc.STALE_AFTER))
    if targets or relevance:
        # Relevance is worked out per request, so rank in memory (bounded).
        rows = query.order_by(Contact.created_at.desc()).limit(2000).all()
        items = [_out(c, name, targets) for c, name in rows]
        if relevance:
            items = [i for i in items if i.role_relevance == relevance]
        items.sort(key=lambda i: (_RANK.get(i.role_relevance or "", 4), i.full_name.lower()))
        total = len(items)
        start = (page - 1) * page_size
        return PeoplePage(items=items[start:start + page_size], total=total, page=page, page_size=page_size)
    total = query.count()
    rows = query.order_by(Contact.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PeoplePage(items=[_out(c, name, targets) for c, name in rows], total=total, page=page, page_size=page_size)


@router.post("/discover", status_code=202, response_model=ResearchRunOut)
def discover(body: DiscoverPeople, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
             db: Session = Depends(get_db)) -> ResearchRunOut:
    """Read the company's own public pages for named people. Runs in the worker."""
    company = db.query(Company).filter(Company.id == body.company_id, Company.account_id == ctx.account.id,
                                       Company.workspace_id == ctx.workspace.id).first()
    if company is None:
        raise NotFoundError("Company not found")
    enforce_costly_action(db, ctx)
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.CONTACTS,
                      status=RunStatus.QUEUED, query=company.name[:400], input={"company_id": str(company.id)},
                      created_by_user_id=ctx.user.id)
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return _run_out(run)


@router.post("/import-csv/preview")
def preview(body: CsvPreview, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING))) -> dict:
    """Show how the columns would be read. Nothing is saved."""
    return svc.csv_preview(body.csv_text)


@router.post("/import-csv")
def import_csv(body: CsvContacts, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> dict:
    return svc.import_contacts_csv(db, ctx, body.csv_text, body.mapping, body.company_id)


@router.post("/{person_id}/conflicts/{index}/resolve", response_model=PersonOut)
def resolve(person_id: uuid.UUID, index: int, body: ResolveConflict, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
            db: Session = Depends(get_db)) -> PersonOut:
    contact = svc.resolve_conflict(db, ctx, svc.get_contact(db, ctx, person_id), index, body.choice)
    return _out(contact, db.get(Company, contact.company_id).name, [])


@router.post("/{person_id}/suppress", status_code=204)
def suppress(person_id: uuid.UUID, body: Suppress, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
             db: Session = Depends(get_db)) -> Response:
    svc.suppress(db, ctx, svc.get_contact(db, ctx, person_id), body.reason)
    return Response(status_code=204)


@router.delete("/{person_id}", status_code=204)
def erase(person_id: uuid.UUID, remember: bool = True, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
          db: Session = Depends(get_db)) -> Response:
    svc.delete_person(db, ctx, svc.get_contact(db, ctx, person_id), remember)
    return Response(status_code=204)

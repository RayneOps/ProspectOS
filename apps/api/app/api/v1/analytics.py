from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context
from app.core.permissions import VIEW_ANALYTICS, require_permission
from app.db.session import get_db
from app.models.agents import AgentRun, UsageEvent
from app.models.enums import BusinessProfileStatus, IcpStatus
from app.models.intelligence import BusinessProfile, Competitor, IcpDefinition, ResearchRun
from app.models.outreach import OutboundMessage
from app.models.pipeline import Meeting, Reply
from app.models.prospecting import Company, Contact, Lead

router = APIRouter(prefix="/analytics", tags=["analytics"])

# Rates are only shown once there are enough records for them to mean something.
MIN_SAMPLE = 20


def _counts(db: Session, ctx: AuthContext, column, model) -> dict[str, int]:
    rows = (db.query(column, func.count()).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)
            .group_by(column).all())
    return {str(getattr(k, "value", k)): int(n) for k, n in rows}


def _total(db: Session, ctx: AuthContext, model, *extra) -> int:
    q = db.query(func.count()).select_from(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)
    for clause in extra:
        q = q.filter(clause)
    return int(q.scalar() or 0)


def _rate(numerator: int, denominator: int, label: str) -> dict[str, Any]:
    if denominator < MIN_SAMPLE:
        return {"label": label, "value": None, "numerator": numerator, "denominator": denominator,
                "reason": f"Needs at least {MIN_SAMPLE} records; there are {denominator}."}
    return {"label": label, "value": round(numerator / denominator, 4), "numerator": numerator, "denominator": denominator, "reason": None}


@router.get("/overview")
def overview(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict[str, Any]:
    require_permission(ctx.permissions, VIEW_ANALYTICS)
    companies = _total(db, ctx, Company)
    contacts = _total(db, ctx, Contact)
    leads = _total(db, ctx, Lead)
    lead_status = _counts(db, ctx, Lead.status, Lead)
    sent = _total(db, ctx, OutboundMessage, OutboundMessage.sent_at.isnot(None)) if hasattr(OutboundMessage, "sent_at") else 0
    replies = _total(db, ctx, Reply)
    meetings = _total(db, ctx, Meeting)

    since = datetime.now(timezone.utc) - timedelta(days=30)
    usage_rows = (db.query(UsageEvent.model, func.coalesce(func.sum(UsageEvent.quantity), 0), func.count())
                  .filter(UsageEvent.account_id == ctx.account.id, UsageEvent.workspace_id == ctx.workspace.id,
                          UsageEvent.occurred_at >= since).group_by(UsageEvent.model).all())
    usage = [{"model": m, "tokens": int(t), "requests": int(n)} for m, t, n in usage_rows]

    generic_contacts = sum(1 for (raw,) in db.query(Contact.raw_data).filter(
        Contact.account_id == ctx.account.id, Contact.workspace_id == ctx.workspace.id).limit(2000) if (raw or {}).get("generic"))
    with_contacts = db.query(func.count(func.distinct(Contact.company_id))).filter(
        Contact.account_id == ctx.account.id, Contact.workspace_id == ctx.workspace.id).scalar() or 0
    leads_without_icp = _total(db, ctx, Lead, Lead.icp_id.is_(None))
    profile = db.query(BusinessProfile).filter(BusinessProfile.workspace_id == ctx.workspace.id, BusinessProfile.is_primary.is_(True)).first()
    active_icps = _total(db, ctx, IcpDefinition, IcpDefinition.status == IcpStatus.ACTIVE)
    competitors = _total(db, ctx, Competitor)

    recs: list[dict[str, Any]] = []

    def rec(id_: str, title: str, detail: str, evidence: str, link: str) -> None:
        recs.append({"id": id_, "title": title, "detail": detail, "evidence": evidence, "link": link})

    if profile is None:
        rec("profile", "Add your website", "Everything else builds on your business profile.", "No business profile exists.", "/business")
    elif profile.status != BusinessProfileStatus.CONFIRMED:
        rec("confirm", "Confirm your business profile", "Later steps use it as context. Check it and confirm.", f"Profile status is {profile.status.value}.", "/business")
    if profile and active_icps == 0:
        rec("icp", "Activate an ICP", "Leads can be matched to an ICP once one is active.", "No ICP is marked active.", "/icps")
    if companies > with_contacts:
        rec("contacts", "Find contacts for your companies", "Companies without contacts cannot become leads.",
            f"{companies - with_contacts} of {companies} companies have no contacts.", "/prospects")
    if generic_contacts:
        rec("generic", "Look for named people", "Addresses like info@ are generic and rarely reach a decision maker.",
            f"{generic_contacts} contact(s) came from generic public addresses.", "/prospects")
    if leads_without_icp:
        rec("lead-icp", "Link leads to an ICP", "Leads with no ICP cannot be scored against one later.",
            f"{leads_without_icp} of {leads} leads have no ICP.", "/prospects")

    return {
        "funnel": {"companies": companies, "contacts": contacts, "leads": leads, "leads_by_status": lead_status,
                   "messages_sent": sent, "replies": replies, "meetings": meetings},
        "rates": [_rate(replies, sent, "Reply rate"), _rate(meetings, replies, "Meetings per reply")],
        "research": {"runs_by_status": _counts(db, ctx, ResearchRun.status, ResearchRun), "competitors": competitors},
        "agents": {"runs_by_status": _counts(db, ctx, AgentRun.status, AgentRun)},
        "usage": {"window_days": 30, "by_model": usage,
                  "cost": None, "cost_note": "Provider prices are not configured, so no cost is shown."},
        "recommendations": recs,
        "notes": ["Outreach, replies and meetings are not built yet, so those counts stay at zero.",
                  "Figures count records in this workspace. Nothing is estimated."],
    }

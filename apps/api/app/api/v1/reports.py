"""Analytics K: every metric states what it counts, over what, and in which window. Counts come from records in this workspace."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context
from app.core.permissions import VIEW_ANALYTICS, require_permission
from app.db.session import get_db
from app.models.assistant import OutreachDraft, PipelineItem
from app.models.intelligence import IcpDefinition
from app.models.opportunity import OpportunityReport
from app.models.prospecting import Company, Contact

router = APIRouter(prefix="/analytics", tags=["analytics"])
MIN_SAMPLE = 20


def _metric(id_: str, label: str, value: int | float | None, definition: str, link: str, *, numerator: int | None = None,
            denominator: int | None = None, note: str | None = None) -> dict[str, Any]:
    return {"id": id_, "label": label, "value": value, "numerator": numerator, "denominator": denominator, "definition": definition, "link": link, "note": note}


def _rate(id_: str, label: str, num: int, den: int, definition: str, link: str) -> dict[str, Any]:
    if den < MIN_SAMPLE:
        return _metric(id_, label, None, definition, link, numerator=num, denominator=den, note=f"Not enough data: a rate needs at least {MIN_SAMPLE} records, and there are {den}.")
    return _metric(id_, label, round(num / den, 4), definition, link, numerator=num, denominator=den)


@router.get("/report")
def report(days: int = Query(default=90, ge=0, le=3650), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict[str, Any]:
    """days=0 means all time. The window applies to when a record was created (or assessed)."""
    require_permission(ctx.permissions, VIEW_ANALYTICS)
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    scope = lambda m: [m.account_id == ctx.account.id, m.workspace_id == ctx.workspace.id]  # noqa: E731

    def q(model, *flt, col=None):
        query = db.query(func.count()).select_from(model).filter(*scope(model), *flt)
        if since is not None:
            query = query.filter((col or model.created_at) >= since)
        return int(query.scalar() or 0)

    companies = q(Company)
    contacts = q(Contact)
    reachable = q(Contact, Contact.email_state.in_(("verified", "publicly_listed")))
    drafts = q(OutreachDraft)
    approved = q(OutreachDraft, OutreachDraft.status == "approved")
    contacted = q(PipelineItem, PipelineItem.contacted_at.isnot(None))
    won, lost = q(PipelineItem, PipelineItem.status == "won"), q(PipelineItem, PipelineItem.status == "lost")

    rows = (db.query(OpportunityReport).filter(*scope(OpportunityReport)).order_by(OpportunityReport.assessed_at.desc()).limit(5000).all())
    latest: dict = {}
    for r in rows:
        latest.setdefault((r.company_id, r.icp_id), r)
    reports = [r for r in latest.values() if since is None or r.assessed_at >= since]
    decided = [r for r in reports if r.decision in ("accepted", "rejected")]
    accepted = sum(1 for r in decided if r.decision == "accepted")

    def dist(values):
        out: dict[str, int] = {}
        for v in values:
            out[str(v or "unknown")] = out.get(str(v or "unknown"), 0) + 1
        return out

    icp_names = {i.id: i.name for i in db.query(IcpDefinition).filter(*scope(IcpDefinition)).all()}
    cmap = {c.id: c for c in db.query(Company).filter(*scope(Company)).limit(5000).all()}
    by_country = dist(cmap[r.company_id].country for r in reports if r.company_id in cmap)
    by_industry = dist(cmap[r.company_id].industry for r in reports if r.company_id in cmap)
    by_icp = dist(icp_names.get(r.icp_id, "Unknown ICP") for r in reports)

    window = f"the last {days} days" if days else "all time"
    metrics = [
        _metric("companies", "Companies added", companies, f"Companies created in {window}, from any source (import, discovery or manual).", "/prospects"),
        _metric("assessed", "Companies assessed", len({r.company_id for r in reports}), f"Distinct companies with at least one opportunity assessment in {window}.", "/opportunities"),
        _metric("people", "People recorded", contacts, f"People created in {window}.", "/people"),
        _rate("reachable", "People with a usable email", reachable, contacts, "People whose email is verified by a provider or publicly listed on a company page, out of all people created in the window. Not a deliverability guarantee.", "/people"),
        _metric("accepted", "Opportunities accepted", accepted, f"Latest assessments (one per company and ICP) assessed in {window} that you accepted.", "/opportunities"),
        _metric("rejected", "Opportunities rejected", len(decided) - accepted, f"Latest assessments assessed in {window} that you rejected.", "/opportunities"),
        _rate("acceptance", "Acceptance rate", accepted, len(decided), "Accepted out of assessments you have decided on. Undecided assessments are excluded. This is your own judgement, not a prediction.", "/opportunities"),
        _metric("drafts", "Drafts written", drafts, f"Outreach drafts created in {window}. A draft is not a sent message.", "/drafts"),
        _metric("drafts_approved", "Drafts approved", approved, "Drafts you marked approved. ProspectOS does not send anything.", "/drafts"),
        _metric("contacted", "Marked contacted by hand", contacted, "Pipeline items where a person recorded contact. This is not proof that a message was sent.", "/pipeline"),
        _metric("won", "Marked won", won, "Pipeline items a person marked Won. A user-recorded outcome, not independently verified.", "/pipeline"),
        _metric("lost", "Marked lost", lost, "Pipeline items a person marked Lost.", "/pipeline"),
    ]
    status_rows = db.query(PipelineItem.status, func.count()).filter(*scope(PipelineItem)).group_by(PipelineItem.status).all()
    return {
        "window_days": days, "generated_at": datetime.now(timezone.utc).isoformat(), "metrics": metrics,
        "distributions": {
            "likelihood": dist(r.likelihood for r in reports), "data_confidence": dist(r.data_confidence for r in reports),
            "company_fit": dist(r.company_fit for r in reports), "assessed_by_country": by_country, "assessed_by_industry": by_industry,
            "assessed_by_icp": by_icp, "pipeline_now": {s: int(n) for s, n in status_rows}},
        "unsupported": ["Revenue, pipeline value and forecasts (not collected).", "Sent, opened, clicked or replied messages (ProspectOS does not send).",
                        "Cost per prospect (provider prices are not configured).", "CSV/PDF report export (not built)."],
        "notes": ["Rates appear only when there are enough records. Distributions describe the assessments in the window, not the market."],
    }

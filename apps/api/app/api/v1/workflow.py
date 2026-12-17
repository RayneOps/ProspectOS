"""Templates, client approval requests, activity feed, comparison and timeline, people notes and tags, bulk discovery, CSV exports."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.permissions import MANAGE_OUTREACH, MANAGE_PROSPECTING, MANAGE_SETTINGS
from app.db.session import get_db
from app.models.assistant import ActivityEvent, ApprovalRequest, OutreachDraft, OutreachTemplate, PipelineEvent, PipelineItem
from app.models.enums import ResearchType, RunStatus
from app.models.identity import User
from app.models.intelligence import BuyingSignal, ResearchRun
from app.models.opportunity import OpportunityReport
from app.models.prospecting import Company, Contact
from app.services import opportunity as opp_svc
from app.services import outreach as outreach_svc
from app.services import people as people_svc
from app.services.audit import activity, audit
from app.services.discovery import csv_safe
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action

router = APIRouter(tags=["workflow"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _own(db: Session, ctx: AuthContext, model):
    return db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


# ---------------------------------------------------------------- templates
class TemplateIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    channel: str = Field(..., pattern="^(email|linkedin|whatsapp)$")
    guidance: str = Field(..., min_length=10, max_length=1500)


class TemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    channel: str
    guidance: str


@router.get("/outreach/templates", response_model=list[TemplateOut])
def list_templates(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[TemplateOut]:
    return [TemplateOut(id=t.id, name=t.name, channel=t.channel, guidance=t.guidance) for t in _own(db, ctx, OutreachTemplate).order_by(OutreachTemplate.name).all()]


@router.post("/outreach/templates", status_code=201, response_model=TemplateOut)
def create_template(body: TemplateIn, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> TemplateOut:
    """A template is guidance on structure and tone only. Keep facts about companies out of it; drafts take those from evidence."""
    t = OutreachTemplate(account_id=ctx.account.id, workspace_id=ctx.workspace.id, name=body.name.strip(), channel=body.channel,
                         guidance=body.guidance.strip(), created_by_user_id=ctx.user.id)
    db.add(t)
    db.commit()
    return TemplateOut(id=t.id, name=t.name, channel=t.channel, guidance=t.guidance)


@router.delete("/outreach/templates/{template_id}", status_code=204)
def delete_template(template_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> Response:
    t = _own(db, ctx, OutreachTemplate).filter(OutreachTemplate.id == template_id).first()
    if t is None:
        raise NotFoundError("Template not found")
    db.delete(t)
    db.commit()
    return Response(status_code=204)


# ---------------------------------------------------------------- approval requests
class ApprovalIn(BaseModel):
    target_type: str = Field(..., pattern="^(draft|opportunity)$")
    target_id: uuid.UUID
    message: str | None = Field(default=None, max_length=1000)
    reviewer_user_id: uuid.UUID | None = None


class ApprovalRespond(BaseModel):
    decision: str = Field(..., pattern="^(approved|changes_requested)$")
    response: str | None = Field(default=None, max_length=1000)


class ApprovalOut(BaseModel):
    id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    title: str
    message: str | None
    status: str
    response: str | None
    requested_by: str | None
    reviewer: str | None
    created_at: datetime
    decided_at: datetime | None


def _approval_out(db: Session, a: ApprovalRequest) -> ApprovalOut:
    def email(uid):
        u = db.get(User, uid) if uid else None
        return u.email if u else None
    return ApprovalOut(id=a.id, target_type=a.target_type, target_id=a.target_id, title=a.title, message=a.message, status=a.status, response=a.response,
                       requested_by=email(a.requested_by_user_id), reviewer=email(a.reviewer_user_id), created_at=a.created_at, decided_at=a.decided_at)


@router.post("/approvals", status_code=201, response_model=ApprovalOut)
def request_approval(body: ApprovalIn, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> ApprovalOut:
    """Ask someone to review a draft or an opportunity. Reviewers need Member access (approval is not a separate role in V1)."""
    if body.target_type == "draft":
        d = outreach_svc.get_draft(db, ctx, body.target_id)
        title = f"{d.channel.title()} draft for {db.get(Company, d.company_id).name}"
    else:
        r = opp_svc.get_report(db, ctx, body.target_id)
        title = f"Opportunity decision for {db.get(Company, r.company_id).name}"
    if _own(db, ctx, ApprovalRequest).filter(ApprovalRequest.target_id == body.target_id, ApprovalRequest.status == "pending").first():
        raise ConflictError("A review is already pending for this item.", code="already_pending")
    a = ApprovalRequest(account_id=ctx.account.id, workspace_id=ctx.workspace.id, target_type=body.target_type, target_id=body.target_id, title=title,
                        message=(body.message or "").strip() or None, requested_by_user_id=ctx.user.id, reviewer_user_id=body.reviewer_user_id)
    db.add(a)
    db.flush()
    activity(db, ctx, body.target_type, body.target_id, "approval_requested", f"Review requested: {title}")
    audit(db, ctx, "approval.requested", "approval", a.id)
    db.commit()
    return _approval_out(db, a)


@router.get("/approvals", response_model=list[ApprovalOut])
def list_approvals(status: str | None = Query(default=None, pattern="^(pending|approved|changes_requested|withdrawn)$"),
                   ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[ApprovalOut]:
    q = _own(db, ctx, ApprovalRequest)
    if status:
        q = q.filter(ApprovalRequest.status == status)
    return [_approval_out(db, a) for a in q.order_by(ApprovalRequest.created_at.desc()).limit(100).all()]


@router.post("/approvals/{approval_id}/respond", response_model=ApprovalOut)
def respond(approval_id: uuid.UUID, body: ApprovalRespond, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> ApprovalOut:
    a = _own(db, ctx, ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if a is None:
        raise NotFoundError("Review request not found")
    if a.status != "pending":
        raise ValidationAppError("This request has already been handled.", code="already_handled")
    if a.reviewer_user_id and a.reviewer_user_id != ctx.user.id and ctx.role_key not in ("owner", "admin"):
        raise ForbiddenError("This review was assigned to someone else.", code="not_the_reviewer")
    if a.target_type == "draft":
        d = outreach_svc.get_draft(db, ctx, a.target_id)
        if body.decision == "approved":
            outreach_svc.decide_draft(db, ctx, d, "approved", body.response)
        else:
            d.status_reason = (body.response or "Changes requested")[:500]
    else:
        r = opp_svc.get_report(db, ctx, a.target_id)
        opp_svc.decide(db, ctx, r, "accepted" if body.decision == "approved" else "research_more", body.response)
    a.status, a.response, a.decided_by_user_id, a.decided_at = body.decision, (body.response or "").strip() or None, ctx.user.id, _now()
    activity(db, ctx, a.target_type, a.target_id, "approval_" + body.decision, f"{a.title}: {body.decision.replace('_', ' ')}")
    audit(db, ctx, "approval." + body.decision, "approval", a.id)
    db.commit()
    return _approval_out(db, a)


@router.post("/approvals/{approval_id}/withdraw", response_model=ApprovalOut)
def withdraw(approval_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> ApprovalOut:
    a = _own(db, ctx, ApprovalRequest).filter(ApprovalRequest.id == approval_id, ApprovalRequest.status == "pending").first()
    if a is None:
        raise NotFoundError("No pending request found")
    a.status, a.decided_at = "withdrawn", _now()
    db.commit()
    return _approval_out(db, a)


# ---------------------------------------------------------------- activity feed
@router.get("/activity")
def feed(limit: int = Query(default=50, ge=1, le=200), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict[str, Any]:
    """What happened in this workspace, newest first. Built from recorded events only."""
    users: dict = {}

    def who(uid):
        if uid not in users:
            u = db.get(User, uid) if uid else None
            users[uid] = u.email if u else None
        return users[uid]

    items: list[dict] = []
    for e in _own(db, ctx, ActivityEvent).order_by(ActivityEvent.created_at.desc()).limit(limit).all():
        items.append({"at": e.created_at, "who": who(e.user_id), "kind": e.kind, "summary": e.summary})
    for e in _own(db, ctx, PipelineEvent).order_by(PipelineEvent.created_at.desc()).limit(limit).all():
        item = db.get(PipelineItem, e.item_id)
        name = db.get(Company, item.company_id).name if item else ""
        items.append({"at": e.created_at, "who": who(e.user_id), "kind": "pipeline_" + e.kind, "summary": f"{name}: {e.summary}"})
    for r in _own(db, ctx, ResearchRun).filter(ResearchRun.status.in_((RunStatus.SUCCEEDED, RunStatus.FAILED))).order_by(ResearchRun.created_at.desc()).limit(limit).all():
        items.append({"at": r.completed_at or r.created_at, "who": who(r.created_by_user_id), "kind": "run_" + r.status.value,
                      "summary": f"{r.research_type.value.replace('_', ' ')} · {r.query or ''}: {(r.summary or r.error or '')[:160]}"})
    items.sort(key=lambda x: x["at"], reverse=True)
    return {"items": [{**i, "at": i["at"].isoformat()} for i in items[:limit]]}


# ---------------------------------------------------------------- compare and timeline
def _latest_reports(db: Session, ctx: AuthContext, company_id: uuid.UUID) -> OpportunityReport | None:
    return _own(db, ctx, OpportunityReport).filter(OpportunityReport.company_id == company_id).order_by(OpportunityReport.assessed_at.desc()).first()


@router.get("/insights/compare")
def compare(company_ids: str = Query(..., description="Two to five company ids, comma separated"), ctx: AuthContext = Depends(get_auth_context),
            db: Session = Depends(get_db)) -> dict:
    try:
        ids = [uuid.UUID(x) for x in company_ids.split(",") if x.strip()]
    except ValueError as exc:
        raise ValidationAppError("Those company ids are not valid.", code="bad_ids") from exc
    if not 2 <= len(ids) <= 5:
        raise ValidationAppError("Pick two to five companies to compare.", code="bad_count")
    rows = []
    for cid in ids:
        c = _own(db, ctx, Company).filter(Company.id == cid).first()
        if c is None:
            raise NotFoundError("Company not found")
        r = _latest_reports(db, ctx, cid)
        rep = (r.report or {}) if r else {}
        item = _own(db, ctx, PipelineItem).filter(PipelineItem.company_id == cid).order_by(PipelineItem.created_at.desc()).first()
        rows.append({
            "company_id": str(cid), "company": c.name, "country": c.country, "industry": c.industry, "assessed": r is not None,
            "assessed_at": r.assessed_at.isoformat() if r else None, "company_fit": r.company_fit if r else None, "contact_fit": r.contact_fit if r else None,
            "likelihood": r.likelihood if r else None, "data_confidence": r.data_confidence if r else None, "decision": r.decision if r else None,
            "need_evidence": len(rep.get("need_evidence") or []), "dated_signals": sum(1 for s in rep.get("buying_signals") or [] if s.get("date")),
            "unknowns": len(rep.get("unknowns") or []), "risks": len(rep.get("risks") or []), "top_need": ((rep.get("need_evidence") or [{}])[0] or {}).get("statement"),
            "next_action": rep.get("next_action"), "pipeline_status": item.status if item else None,
            "people": _own(db, ctx, Contact).filter(Contact.company_id == cid, Contact.suppressed_at.is_(None)).count()})
    return {"companies": rows, "note": "Values come from each company's latest assessment. An unassessed company shows no scores, not a guess."}


@router.get("/insights/timeline")
def timeline(company_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    c = _own(db, ctx, Company).filter(Company.id == company_id).first()
    if c is None:
        raise NotFoundError("Company not found")
    ev: list[dict] = []
    for r in _own(db, ctx, OpportunityReport).filter(OpportunityReport.company_id == company_id).all():
        ev.append({"at": r.assessed_at, "kind": "assessment", "summary": f"Assessed: fit {r.company_fit}, likelihood {r.likelihood.replace('_', ' ')}, confidence {r.data_confidence}"})
        if r.decided_at:
            ev.append({"at": r.decided_at, "kind": "decision", "summary": f"Decision: {r.decision.replace('_', ' ')}"})
    for s in _own(db, ctx, BuyingSignal).filter(BuyingSignal.company_id == company_id).all():
        ev.append({"at": s.detected_at or s.created_at, "kind": "signal", "summary": f"Signal ({s.signal_type}): {s.description[:200]}"})
    for d in _own(db, ctx, OutreachDraft).filter(OutreachDraft.company_id == company_id).all():
        ev.append({"at": d.created_at, "kind": "draft", "summary": f"{d.channel.title()} draft written ({d.status})"})
    for i in _own(db, ctx, PipelineItem).filter(PipelineItem.company_id == company_id).all():
        for e in db.query(PipelineEvent).filter(PipelineEvent.item_id == i.id).all():
            ev.append({"at": e.created_at, "kind": "pipeline", "summary": e.summary})
    ev.append({"at": c.created_at, "kind": "added", "summary": f"Added to this workspace from {c.source_provider}"})
    ev.sort(key=lambda x: x["at"], reverse=True)
    return {"company": c.name, "events": [{**e, "at": e["at"].isoformat()} for e in ev]}


# ---------------------------------------------------------------- people notes, tags, history, bulk discovery
class PersonPatch(BaseModel):
    notes: str | None = Field(default=None, max_length=3000)
    tags: list[str] | None = Field(default=None, max_length=12)


@router.patch("/people/{person_id}/notes")
def person_notes(person_id: uuid.UUID, body: PersonPatch, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> dict:
    c = people_svc.get_contact(db, ctx, person_id)
    if body.notes is not None and (body.notes.strip() or None) != c.notes:
        c.notes = body.notes.strip() or None
        activity(db, ctx, "person", c.id, "note", f"Notes updated for {c.full_name}")
    if body.tags is not None:
        tags = sorted({t.strip()[:30] for t in body.tags if t.strip()})
        if tags != list(c.tags or []):
            c.tags = tags
            activity(db, ctx, "person", c.id, "tags", f"Tags for {c.full_name}: {', '.join(tags) or 'none'}")
    db.commit()
    return {"notes": c.notes, "tags": c.tags}


@router.get("/people/{person_id}/history")
def person_history(person_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[dict]:
    c = people_svc.get_contact(db, ctx, person_id)
    rows = _own(db, ctx, ActivityEvent).filter(ActivityEvent.entity_type == "person", ActivityEvent.entity_id == c.id).order_by(ActivityEvent.created_at.desc()).all()
    return [{"at": r.created_at.isoformat(), "kind": r.kind, "summary": r.summary} for r in rows]


class BulkDiscover(BaseModel):
    company_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=10)


@router.post("/people/discover-bulk", status_code=202)
def discover_bulk(body: BulkDiscover, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> dict:
    """Queue people discovery for up to ten companies. Each counts toward your daily AI limit; it stops cleanly when the limit is reached."""
    started, skipped = [], []
    for cid in dict.fromkeys(body.company_ids):
        c = _own(db, ctx, Company).filter(Company.id == cid).first()
        if c is None:
            skipped.append({"company_id": str(cid), "reason": "not found"})
            continue
        try:
            enforce_costly_action(db, ctx)
        except Exception as exc:  # quota or approval gate: stop, keep what was queued
            skipped.append({"company_id": str(cid), "reason": getattr(exc, "message", "limit reached")})
            break
        run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.CONTACTS, status=RunStatus.QUEUED,
                          query=c.name[:400], input={"company_id": str(c.id)}, created_by_user_id=ctx.user.id)
        db.add(run)
        db.commit()
        dispatch("research.execute", run.id, "research", background)
        started.append({"company_id": str(c.id), "company": c.name, "run_id": str(run.id)})
    return {"started": started, "skipped": skipped}


# ---------------------------------------------------------------- CSV exports
def _csv(filename: str, header: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([csv_safe(v) for v in r])
    return Response(content=buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/data/export/companies.csv")
def companies_csv(ctx: AuthContext = Depends(require(MANAGE_SETTINGS)), db: Session = Depends(get_db)) -> Response:
    rows = _own(db, ctx, Company).order_by(Company.name).all()
    audit(db, ctx, "export.companies_csv", "workspace", ctx.workspace.id, rows=len(rows))
    db.commit()
    return _csv("companies.csv", ["name", "website", "domain", "country", "industry", "employee_range", "source", "source_url"],
                [[c.name, c.website_url, c.domain_normalized, c.country, c.industry, c.employee_range, c.source_provider, c.source_url] for c in rows])


@router.get("/data/export/people.csv")
def people_csv(ctx: AuthContext = Depends(require(MANAGE_SETTINGS)), db: Session = Depends(get_db)) -> Response:
    """Contact details are sensitive, so this is limited to Owners and Admins. People on the do-not-contact list are left out."""
    rows = _own(db, ctx, Contact).filter(Contact.suppressed_at.is_(None)).order_by(Contact.full_name).all()
    names = {c.id: c.name for c in _own(db, ctx, Company).all()}
    audit(db, ctx, "export.people_csv", "workspace", ctx.workspace.id, rows=len(rows))
    db.commit()
    return _csv("people.csv", ["name", "title", "company", "email", "email_state", "linkedin", "source", "source_url", "tags"],
                [[p.full_name, p.title, names.get(p.company_id), p.email, people_svc.effective_email_state(p), p.linkedin_url, p.source_provider, p.source_url, "; ".join(p.tags or [])] for p in rows])


@router.get("/analytics/report.csv")
def report_csv(days: int = Query(default=90, ge=0, le=3650), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    """The reports page as a CSV: each metric with its numerator, denominator and definition, then the distributions."""
    from app.api.v1.reports import report as build

    data = build(days=days, ctx=ctx, db=db)
    rows: list[list] = [["metric", "value", "numerator", "denominator", "definition", "note"]]
    rows += [[m["label"], m["value"], m["numerator"], m["denominator"], m["definition"], m["note"]] for m in data["metrics"]]
    rows.append([])
    rows.append(["distribution", "group", "count"])
    for name, groups in data["distributions"].items():
        rows += [[name, k, v] for k, v in groups.items()]
    buf = io.StringIO()
    w = csv.writer(buf)
    for r in rows:
        w.writerow([csv_safe(v) for v in r])
    return Response(content=buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="prospectos-report.csv"'})

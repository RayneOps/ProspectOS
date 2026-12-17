from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.business import _run_out
from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import NotFoundError
from app.core.permissions import MANAGE_PROSPECTING
from app.db.session import get_db
from app.models.enums import ResearchType, RunStatus
from app.models.intelligence import BuyingSignal, ResearchRun
from app.models.opportunity import OpportunityReport
from app.models.prospecting import Company
from app.schemas.business import ResearchRunOut
from app.services import opportunity as svc
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


class AssessIn(BaseModel):
    company_id: uuid.UUID
    icp_id: uuid.UUID


class DecisionIn(BaseModel):
    decision: str = Field(..., pattern="^(accepted|rejected|research_more)$")
    reason: str | None = Field(default=None, max_length=1000)


class SignalIn(BaseModel):
    company_id: uuid.UUID
    signal_type: str = Field(default="other", max_length=40)
    description: str = Field(..., min_length=3, max_length=1000)
    source_url: str | None = Field(default=None, max_length=2048)
    signal_date: date | None = None


class SignalOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID | None
    signal_type: str
    description: str
    source_url: str | None
    signal_date: date | None


class ReportSummary(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    icp_id: uuid.UUID | None
    icp_name: str | None
    company_fit: str
    contact_fit: str | None
    likelihood: str
    data_confidence: str
    decision: str
    assessed_at: datetime
    next_action: str | None


class ReportDetail(ReportSummary):
    report: dict[str, Any]
    decision_reason: str | None
    decided_at: datetime | None
    icp_version_number: int
    policy_version: str


class ReportPage(BaseModel):
    items: list[ReportSummary]
    total: int
    page: int
    page_size: int


def _summary(r: OpportunityReport, company_name: str) -> ReportSummary:
    rep = r.report or {}
    return ReportSummary(
        id=r.id, company_id=r.company_id, company_name=company_name, icp_id=r.icp_id, icp_name=(rep.get("icp") or {}).get("name"),
        company_fit=r.company_fit, contact_fit=r.contact_fit, likelihood=r.likelihood, data_confidence=r.data_confidence,
        decision=r.decision, assessed_at=r.assessed_at, next_action=rep.get("next_action"))


@router.post("/assess", status_code=202, response_model=ResearchRunOut)
def assess(body: AssessIn, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
           db: Session = Depends(get_db)) -> ResearchRunOut:
    """Queue an assessment of one company against one active ICP. Runs in the worker."""
    company, icp = svc.ensure_assessable(db, ctx, body.company_id, body.icp_id)
    enforce_costly_action(db, ctx)
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.OPPORTUNITY,
                      status=RunStatus.QUEUED, query=company.name[:400], input={"company_id": str(company.id), "icp_id": str(icp.id)},
                      created_by_user_id=ctx.user.id)
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return _run_out(run)


@router.get("", response_model=ReportPage)
def list_reports(
    company_id: uuid.UUID | None = None, icp_id: uuid.UUID | None = None,
    likelihood: str | None = Query(default=None, pattern="^(high|moderate|possible|low|cannot_assess)$"),
    decision: str | None = Query(default=None, pattern="^(open|accepted|rejected|research_more)$"),
    history: bool = False, page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db),
) -> ReportPage:
    query = (db.query(OpportunityReport, Company.name).join(Company, Company.id == OpportunityReport.company_id)
             .filter(OpportunityReport.account_id == ctx.account.id, OpportunityReport.workspace_id == ctx.workspace.id))
    if company_id:
        query = query.filter(OpportunityReport.company_id == company_id)
    if icp_id:
        query = query.filter(OpportunityReport.icp_id == icp_id)
    rows = query.order_by(OpportunityReport.assessed_at.desc()).limit(3000).all()
    if not history:  # latest assessment per company and ICP
        seen: set[tuple] = set()
        latest = []
        for r, name in rows:
            key = (r.company_id, r.icp_id)
            if key not in seen:
                seen.add(key)
                latest.append((r, name))
        rows = latest
    if likelihood:
        rows = [(r, n) for r, n in rows if r.likelihood == likelihood]
    if decision:
        rows = [(r, n) for r, n in rows if r.decision == decision]
    order = {"high": 0, "moderate": 1, "possible": 2, "cannot_assess": 3, "low": 4}
    rows.sort(key=lambda x: (order.get(x[0].likelihood, 5), -x[0].assessed_at.timestamp()))
    start = (page - 1) * page_size
    return ReportPage(items=[_summary(r, n) for r, n in rows[start:start + page_size]], total=len(rows), page=page, page_size=page_size)


@router.get("/signals", response_model=list[SignalOut])
def list_signals(company_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[SignalOut]:
    rows = (db.query(BuyingSignal).filter(BuyingSignal.account_id == ctx.account.id, BuyingSignal.workspace_id == ctx.workspace.id,
                                          BuyingSignal.company_id == company_id).order_by(BuyingSignal.created_at.desc()).all())
    return [SignalOut(id=r.id, company_id=r.company_id, signal_type=r.signal_type, description=r.description,
                      source_url=(r.metadata_json or {}).get("url"), signal_date=r.detected_at.date() if r.detected_at else None) for r in rows]


@router.post("/signals", status_code=201, response_model=SignalOut)
def add_signal(body: SignalIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> SignalOut:
    """Record a buying signal you found yourself. It counts as credible only with a source address and a date."""
    r = svc.add_signal(db, ctx, body.company_id, body.signal_type, body.description, body.source_url, body.signal_date)
    return SignalOut(id=r.id, company_id=r.company_id, signal_type=r.signal_type, description=r.description,
                     source_url=(r.metadata_json or {}).get("url"), signal_date=r.detected_at.date() if r.detected_at else None)


@router.delete("/signals/{signal_id}", status_code=204)
def delete_signal(signal_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> Response:
    row = db.query(BuyingSignal).filter(BuyingSignal.id == signal_id, BuyingSignal.account_id == ctx.account.id,
                                        BuyingSignal.workspace_id == ctx.workspace.id).first()
    if row is None:
        raise NotFoundError("Signal not found")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.get("/{report_id}", response_model=ReportDetail)
def get_report(report_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> ReportDetail:
    r = svc.get_report(db, ctx, report_id)
    name = db.get(Company, r.company_id).name
    return ReportDetail(**_summary(r, name).model_dump(), report=r.report, decision_reason=r.decision_reason, decided_at=r.decided_at,
                        icp_version_number=r.icp_version_number, policy_version=r.policy_version)


@router.post("/{report_id}/decision")
def decide(report_id: uuid.UUID, body: DecisionIn, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
           db: Session = Depends(get_db)) -> dict:
    """Accept, reject or ask for more research. This records your decision; it never changes how the report is scored."""
    row = svc.get_report(db, ctx, report_id)
    result = svc.decide(db, ctx, row, body.decision, body.reason)
    return {"decision": row.decision, **result}

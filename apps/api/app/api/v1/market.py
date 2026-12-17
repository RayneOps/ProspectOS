from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Response
from sqlalchemy.orm import Session
from urllib.parse import urlsplit

from app.api.v1.business import _run_out
from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import MANAGE_INTELLIGENCE
from app.db.session import get_db
from app.models.enums import ResearchType, RunStatus
from app.models.intelligence import Competitor, MarketSegment, ResearchRun
from app.schemas.business import ResearchRunOut
from app.schemas.market import CompetitorCreate, CompetitorCreated, CompetitorOut, SegmentOut, SegmentUpdate
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action
from app.services.web_fetch import normalise_url

router = APIRouter(prefix="/market", tags=["market"])


def _scope(q, model, ctx: AuthContext):
    return q.filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


@router.get("/competitors", response_model=list[CompetitorOut])
def list_competitors(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    return _scope(db.query(Competitor), Competitor, ctx).order_by(Competitor.created_at.desc()).all()


@router.post("/competitors", status_code=202, response_model=CompetitorCreated)
def add_competitor(
    body: CompetitorCreate, background: BackgroundTasks,
    ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)), db: Session = Depends(get_db),
) -> CompetitorCreated:
    url = normalise_url(body.website_url)
    if _scope(db.query(Competitor), Competitor, ctx).filter(Competitor.website_url == url).first():
        raise ConflictError("This competitor is already added", code="competitor_exists")
    enforce_costly_action(db, ctx)
    competitor = Competitor(account_id=ctx.account.id, workspace_id=ctx.workspace.id,
                            name=(body.name or urlsplit(url).hostname or url).strip(), website_url=url)
    db.add(competitor)
    db.flush()
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.COMPETITOR,
                      status=RunStatus.QUEUED, query=url, input={"competitor_id": str(competitor.id)},
                      created_by_user_id=ctx.user.id)
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return CompetitorCreated(competitor=CompetitorOut.model_validate(competitor), run=_run_out(run))


@router.delete("/competitors/{competitor_id}", status_code=204)
def delete_competitor(competitor_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
                      db: Session = Depends(get_db)) -> Response:
    row = _scope(db.query(Competitor), Competitor, ctx).filter(Competitor.id == competitor_id).first()
    if row is None:
        raise NotFoundError("Competitor not found")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.get("/segments", response_model=list[SegmentOut])
def list_segments(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    return _scope(db.query(MarketSegment), MarketSegment, ctx).order_by(MarketSegment.priority, MarketSegment.created_at).all()


@router.post("/segments/generate", status_code=202, response_model=ResearchRunOut)
def generate_segments(
    background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)), db: Session = Depends(get_db),
) -> ResearchRunOut:
    enforce_costly_action(db, ctx)
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.SEGMENTATION,
                      status=RunStatus.QUEUED, query="segment proposal", input={}, created_by_user_id=ctx.user.id)
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return _run_out(run)


@router.patch("/segments/{segment_id}", response_model=SegmentOut)
def update_segment(segment_id: uuid.UUID, body: SegmentUpdate,
                   ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)), db: Session = Depends(get_db)):
    row = _scope(db.query(MarketSegment), MarketSegment, ctx).filter(MarketSegment.id == segment_id).first()
    if row is None:
        raise NotFoundError("Segment not found")
    for key, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, key, value)
    db.commit()
    return row

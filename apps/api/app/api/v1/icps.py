from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.permissions import MANAGE_INTELLIGENCE
from app.db.session import get_db
from app.api.v1.business import _run_out
from app.models.enums import IcpStatus, ResearchType, RunStatus
from app.models.intelligence import IcpDefinition, IcpVersion, ResearchRun
from app.schemas.business import ResearchRunOut
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action
from app.schemas.market import (
    IcpCreate, IcpDetail, IcpGenerate, IcpOut, IcpStatusUpdate, IcpVersionCreate, IcpVersionOut,
)
from app.services import icp as svc

router = APIRouter(prefix="/icps", tags=["icps"])


def _version_out(v: IcpVersion | None) -> IcpVersionOut | None:
    return IcpVersionOut.model_validate(v) if v else None


def _out(db: Session, icp: IcpDefinition) -> IcpOut:
    return IcpOut(id=icp.id, name=icp.name, description=icp.description, status=icp.status.value,
                  current_version_number=icp.current_version_number,
                  current=_version_out(svc.current_version(db, icp)), updated_at=icp.updated_at)


@router.get("", response_model=list[IcpOut])
def list_icps(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[IcpOut]:
    rows = (db.query(IcpDefinition)
            .filter(IcpDefinition.account_id == ctx.account.id, IcpDefinition.workspace_id == ctx.workspace.id)
            .order_by(IcpDefinition.created_at.desc()).all())
    return [_out(db, r) for r in rows]


@router.post("", status_code=201, response_model=IcpOut)
def create(body: IcpCreate, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)), db: Session = Depends(get_db)) -> IcpOut:
    return _out(db, svc.create_icp(db, ctx, name=body.name, description=body.description, content=body.content))


@router.post("/generate", status_code=202, response_model=ResearchRunOut)
def generate(body: IcpGenerate, background: BackgroundTasks,
             ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)), db: Session = Depends(get_db)) -> ResearchRunOut:
    """Queue an ICP draft. It takes a minute or two, so the caller polls the run and then lists ICPs."""
    svc.ensure_can_generate(db, ctx)
    enforce_costly_action(db, ctx)
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.ICP,
                      status=RunStatus.QUEUED, query="icp draft", input={"name": body.name},
                      created_by_user_id=ctx.user.id)
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return _run_out(run)


@router.get("/{icp_id}", response_model=IcpDetail)
def detail(icp_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> IcpDetail:
    icp = svc.get_icp(db, ctx, icp_id)
    versions = db.query(IcpVersion).filter(IcpVersion.icp_id == icp.id).order_by(IcpVersion.version_number.desc()).all()
    base = _out(db, icp)
    return IcpDetail(**base.model_dump(), versions=[IcpVersionOut.model_validate(v) for v in versions])


@router.post("/{icp_id}/versions", status_code=201, response_model=IcpOut)
def new_version(icp_id: uuid.UUID, body: IcpVersionCreate, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
                db: Session = Depends(get_db)) -> IcpOut:
    icp = svc.get_icp(db, ctx, icp_id)
    svc.add_version(db, ctx, icp, body.content, body.rationale)
    return _out(db, icp)


@router.post("/{icp_id}/status", response_model=IcpOut)
def set_status(icp_id: uuid.UUID, body: IcpStatusUpdate, ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
               db: Session = Depends(get_db)) -> IcpOut:
    icp = svc.get_icp(db, ctx, icp_id)
    icp.status = IcpStatus(body.status)
    db.commit()
    return _out(db, icp)

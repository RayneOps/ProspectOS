from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import ConflictError
from app.core.permissions import MANAGE_SETTINGS
from app.db.session import get_db
from app.models.identity import Workspace
from app.schemas.auth import WorkspaceCreateRequest, WorkspaceResponse
from app.services.auth_service import _slugify

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[Workspace]:
    return (
        db.query(Workspace)
        .filter(Workspace.account_id == ctx.account.id)
        .order_by(Workspace.is_default.desc(), Workspace.created_at.asc())
        .all()
    )


@router.post("", status_code=201, response_model=WorkspaceResponse)
def create_workspace(
    body: WorkspaceCreateRequest,
    ctx: AuthContext = Depends(require(MANAGE_SETTINGS)),
    db: Session = Depends(get_db),
) -> Workspace:
    slug = _slugify(body.name)
    if db.query(Workspace).filter(Workspace.account_id == ctx.account.id, Workspace.slug == slug).first():
        raise ConflictError("A workspace with this name already exists", code="workspace_exists")
    workspace = Workspace(account_id=ctx.account.id, name=body.name.strip(), slug=slug, is_default=False)
    db.add(workspace)
    db.commit()
    return workspace

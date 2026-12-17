from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.core.permissions import MANAGE_MEMBERS, MANAGE_SETTINGS
from app.db.session import get_db
from app.models.identity import Membership, User, Workspace, WorkspaceMember
from app.schemas.auth import WorkspaceCreateRequest, WorkspaceResponse
from app.services.access import accessible_workspaces, assign
from app.services.auth_service import _slugify

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


class WorkspaceMemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str


class WorkspaceMemberAdd(BaseModel):
    user_id: uuid.UUID


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[Workspace]:
    return accessible_workspaces(db, account_id=ctx.account.id, user_id=ctx.user.id, role_key=ctx.role_key)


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


def _workspace(db: Session, ctx: AuthContext, workspace_id: uuid.UUID) -> Workspace:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id, Workspace.account_id == ctx.account.id).first()
    if ws is None:
        raise NotFoundError("Workspace not found")
    return ws


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberOut])
def workspace_members(workspace_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_MEMBERS)),
                      db: Session = Depends(get_db)) -> list[WorkspaceMemberOut]:
    ws = _workspace(db, ctx, workspace_id)
    rows = (db.query(User).join(WorkspaceMember, WorkspaceMember.user_id == User.id)
            .filter(WorkspaceMember.workspace_id == ws.id).order_by(User.email).all())
    return [WorkspaceMemberOut(user_id=u.id, email=u.email, full_name=u.full_name) for u in rows]


@router.post("/{workspace_id}/members", status_code=201, response_model=WorkspaceMemberOut)
def add_workspace_member(workspace_id: uuid.UUID, body: WorkspaceMemberAdd,
                         ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)) -> WorkspaceMemberOut:
    ws = _workspace(db, ctx, workspace_id)
    # Only people who already belong to this account can be assigned.
    member = db.query(Membership).filter(Membership.account_id == ctx.account.id, Membership.user_id == body.user_id).first()
    user = db.get(User, body.user_id) if member else None
    if user is None:
        raise ValidationAppError("That person is not a member of this account", code="not_a_member")
    assign(db, account_id=ctx.account.id, workspace_id=ws.id, user_id=user.id)
    from app.services.audit import audit
    audit(db, ctx, "workspace.member_assigned", "workspace", ws.id, user_id=str(user.id))
    db.commit()
    return WorkspaceMemberOut(user_id=user.id, email=user.email, full_name=user.full_name)


@router.delete("/{workspace_id}/members/{user_id}", status_code=204)
def remove_workspace_member(workspace_id: uuid.UUID, user_id: uuid.UUID,
                            ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)) -> Response:
    ws = _workspace(db, ctx, workspace_id)
    row = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == ws.id, WorkspaceMember.user_id == user_id).first()
    if row is None:
        raise NotFoundError("That person is not assigned to this workspace")
    db.delete(row)
    from app.services.audit import audit
    audit(db, ctx, "workspace.member_removed", "workspace", ws.id, user_id=str(user_id))
    db.commit()
    return Response(status_code=204)

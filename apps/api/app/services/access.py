from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.identity import Workspace, WorkspaceMember

FULL_ACCESS_ROLES = {"owner", "admin"}


def sees_every_workspace(role_key: str) -> bool:
    return role_key in FULL_ACCESS_ROLES


def accessible_workspaces(db: Session, *, account_id: uuid.UUID, user_id: uuid.UUID, role_key: str) -> list[Workspace]:
    query = db.query(Workspace).filter(Workspace.account_id == account_id)
    if not sees_every_workspace(role_key):
        query = query.join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id).filter(
            WorkspaceMember.user_id == user_id)
    return query.order_by(Workspace.is_default.desc(), Workspace.created_at.asc()).all()


def assign(db: Session, *, account_id: uuid.UUID, workspace_id: uuid.UUID, user_id: uuid.UUID) -> None:
    exists = db.query(WorkspaceMember).filter(
        WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id).first()
    if exists is None:
        db.add(WorkspaceMember(account_id=account_id, workspace_id=workspace_id, user_id=user_id))

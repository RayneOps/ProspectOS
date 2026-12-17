"""Append-only audit and activity records. Content is never stored here, only who did what to which record."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.models.agents import AuditLog
from app.models.assistant import ActivityEvent


def audit(db: Session, ctx: AuthContext, action: str, resource_type: str | None = None, resource_id: uuid.UUID | None = None, **meta) -> None:
    db.add(AuditLog(account_id=ctx.account.id, workspace_id=ctx.workspace.id, actor_user_id=ctx.user.id, action=action,
                    resource_type=resource_type, resource_id=resource_id, metadata_json=meta))


def activity(db: Session, ctx: AuthContext, entity_type: str, entity_id: uuid.UUID, kind: str, summary: str) -> None:
    db.add(ActivityEvent(account_id=ctx.account.id, workspace_id=ctx.workspace.id, user_id=ctx.user.id, entity_type=entity_type,
                         entity_id=entity_id, kind=kind, summary=summary[:500], created_at=datetime.now(timezone.utc)))

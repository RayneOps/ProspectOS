from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import NotFoundError
from app.core.permissions import MANAGE_PROSPECTING
from app.db.session import get_db
from app.models.assistant import AssistantTask
from app.services import assistant as svc

router = APIRouter(prefix="/assistant", tags=["assistant"])


class TaskIn(BaseModel):
    request: str = Field(..., min_length=3, max_length=2000)
    company_ids: list[uuid.UUID] = Field(default_factory=list, max_length=5)
    parent_task_id: uuid.UUID | None = None


class ActionIn(BaseModel):
    decision: str = Field(..., pattern="^(approve|dismiss)$")


class TaskOut(BaseModel):
    id: uuid.UUID
    request: str
    status: str
    intent: str | None
    context: dict[str, Any]
    steps: list[Any]
    result: dict[str, Any]
    error: str | None
    parent_task_id: uuid.UUID | None
    created_at: datetime
    completed_at: datetime | None


class TaskPage(BaseModel):
    items: list[TaskOut]
    total: int
    page: int
    page_size: int


def _out(t: AssistantTask) -> TaskOut:
    return TaskOut(id=t.id, request=t.request, status=t.status, intent=t.intent, context=t.context, steps=t.steps, result=t.result,
                   error=t.error, parent_task_id=t.parent_task_id, created_at=t.created_at, completed_at=t.completed_at)


def _get(db: Session, ctx: AuthContext, task_id: uuid.UUID) -> AssistantTask:
    row = db.query(AssistantTask).filter(AssistantTask.id == task_id, AssistantTask.account_id == ctx.account.id,
                                         AssistantTask.workspace_id == ctx.workspace.id).first()
    if row is None:
        raise NotFoundError("Task not found")
    return row


@router.post("/tasks", status_code=202, response_model=TaskOut)
def create_task(body: TaskIn, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                db: Session = Depends(get_db)) -> TaskOut:
    """Ask the assistant something about this workspace. It answers from your records and may propose actions for you to approve."""
    return _out(svc.start_task(db, ctx, body.request, {"company_ids": [str(c) for c in body.company_ids]}, body.parent_task_id, background))


@router.get("/tasks", response_model=TaskPage)
def list_tasks(page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
               ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> TaskPage:
    q = db.query(AssistantTask).filter(AssistantTask.account_id == ctx.account.id, AssistantTask.workspace_id == ctx.workspace.id)
    total = q.count()
    rows = q.order_by(AssistantTask.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return TaskPage(items=[_out(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> TaskOut:
    return _out(_get(db, ctx, task_id))


@router.post("/tasks/{task_id}/actions/{index}")
def handle_action(task_id: uuid.UUID, index: int, body: ActionIn, background: BackgroundTasks,
                  ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> dict:
    """Approve or dismiss one action the assistant proposed. Nothing runs until you approve it."""
    return svc.act(db, ctx, _get(db, ctx, task_id), index, body.decision, background)

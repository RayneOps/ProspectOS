from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.permissions import MANAGE_PIPELINE
from app.db.session import get_db
from app.models.assistant import PipelineEvent, PipelineItem
from app.models.identity import User
from app.models.prospecting import Company, Contact
from app.services import pipeline as svc

router = APIRouter(prefix="/pipeline", tags=["pipeline"])
_UNSET = object()


class ItemIn(BaseModel):
    company_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    status: str = Field(default="new", pattern="^(new|researching|qualified|disqualified|contacted|opportunity|won|lost)$")
    next_action: str | None = Field(default=None, max_length=300)


class ItemPatch(BaseModel):
    status: str | None = Field(default=None, pattern="^(new|researching|qualified|disqualified|contacted|opportunity|won|lost)$")
    owner_user_id: uuid.UUID | None = None
    next_action: str | None = Field(default=None, max_length=300)
    follow_up_on: date | None = None
    outcome: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=5000)


class ItemOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    contact_id: uuid.UUID | None
    contact_name: str | None
    status: str
    owner_user_id: uuid.UUID | None
    owner_email: str | None
    next_action: str | None
    follow_up_on: date | None
    overdue: bool
    notes: str | None
    outcome: str | None
    contacted_at: datetime | None
    source: str
    updated_at: datetime


class ItemPage(BaseModel):
    items: list[ItemOut]
    total: int
    page: int
    page_size: int


class EventOut(BaseModel):
    id: uuid.UUID
    kind: str
    summary: str
    user_email: str | None
    created_at: datetime


def _out(db: Session, r: PipelineItem) -> ItemOut:
    company = db.get(Company, r.company_id)
    contact = db.get(Contact, r.contact_id) if r.contact_id else None
    owner = db.get(User, r.owner_user_id) if r.owner_user_id else None
    due = r.follow_up_on.date() if r.follow_up_on else None
    return ItemOut(id=r.id, company_id=r.company_id, company_name=company.name if company else "(removed)", contact_id=r.contact_id,
                   contact_name=contact.full_name if contact else None, status=r.status, owner_user_id=r.owner_user_id,
                   owner_email=owner.email if owner else None, next_action=r.next_action, follow_up_on=due,
                   overdue=bool(due and due < datetime.now(timezone.utc).date() and r.status not in ("won", "lost", "disqualified")),
                   notes=r.notes, outcome=r.outcome, contacted_at=r.contacted_at, source=r.source, updated_at=r.updated_at)


@router.get("", response_model=ItemPage)
def list_items(status: str | None = None, owner: uuid.UUID | None = None, overdue: bool = False,
               page: int = Query(default=1, ge=1), page_size: int = Query(default=100, ge=1, le=200),
               ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> ItemPage:
    q = db.query(PipelineItem).filter(PipelineItem.account_id == ctx.account.id, PipelineItem.workspace_id == ctx.workspace.id)
    if status:
        q = q.filter(PipelineItem.status == status)
    if owner:
        q = q.filter(PipelineItem.owner_user_id == owner)
    rows = q.order_by(PipelineItem.updated_at.desc()).all()
    out = [_out(db, r) for r in rows]
    if overdue:
        out = [o for o in out if o.overdue]
    start = (page - 1) * page_size
    return ItemPage(items=out[start:start + page_size], total=len(out), page=page, page_size=page_size)


@router.post("", status_code=201, response_model=ItemOut)
def add(body: ItemIn, ctx: AuthContext = Depends(require(MANAGE_PIPELINE)), db: Session = Depends(get_db)) -> ItemOut:
    return _out(db, svc.add_item(db, ctx, body.company_id, body.contact_id, body.status, body.next_action))


@router.patch("/{item_id}", response_model=ItemOut)
def update(item_id: uuid.UUID, body: ItemPatch, ctx: AuthContext = Depends(require(MANAGE_PIPELINE)), db: Session = Depends(get_db)) -> ItemOut:
    """Change only the fields you send. 'Contacted' means you recorded it yourself; it is not proof anything was sent."""
    item = svc.get_item(db, ctx, item_id)
    changes: dict[str, Any] = {}
    for key in body.model_fields_set:
        value = getattr(body, key)
        if key == "follow_up_on":
            value = datetime(value.year, value.month, value.day, tzinfo=timezone.utc) if value else None
        changes[key] = value
    return _out(db, svc.update_item(db, ctx, item, changes))


@router.get("/{item_id}/history", response_model=list[EventOut])
def history(item_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[EventOut]:
    item = svc.get_item(db, ctx, item_id)
    rows = db.query(PipelineEvent).filter(PipelineEvent.item_id == item.id).order_by(PipelineEvent.created_at.desc()).all()
    users = {u.id: u.email for u in db.query(User).filter(User.id.in_([r.user_id for r in rows if r.user_id])).all()} if rows else {}
    return [EventOut(id=r.id, kind=r.kind, summary=r.summary, user_email=users.get(r.user_id), created_at=r.created_at) for r in rows]


@router.get("/report/summary")
def report(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """A per-workspace (per-client) summary. Counts of records in this workspace only."""
    from app.models.assistant import OutreachDraft
    from app.models.opportunity import OpportunityReport

    def count(model, *flt):
        return db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id, *flt).count()

    by_status = {s: count(PipelineItem, PipelineItem.status == s) for s in svc.STATUSES}
    return {
        "workspace": {"id": str(ctx.workspace.id), "name": ctx.workspace.name}, "generated_at": datetime.now(timezone.utc).isoformat(),
        "records": {"companies": count(Company), "people": count(Contact), "assessments": count(OpportunityReport),
                    "drafts": count(OutreachDraft), "drafts_approved": count(OutreachDraft, OutreachDraft.status == "approved")},
        "pipeline": by_status,
        "note": "Counts come from this workspace only. 'Contacted' is recorded by people after acting outside ProspectOS; it does not prove a message was sent.",
    }

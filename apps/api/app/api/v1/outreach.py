from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.business import _run_out
from app.core.deps import AuthContext, get_auth_context, require
from app.core.permissions import MANAGE_OUTREACH
from app.db.session import get_db
from app.models.assistant import OutreachDraft
from app.models.enums import ResearchType, RunStatus
from app.models.intelligence import ResearchRun
from app.models.prospecting import Company, Contact
from app.schemas.business import ResearchRunOut
from app.services import outreach as svc
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action

router = APIRouter(prefix="/outreach", tags=["outreach"])


class DraftIn(BaseModel):
    company_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    channel: str = Field(default="email", pattern="^(email|linkedin|whatsapp)$")
    tone: str = Field(default="professional", pattern="^(professional|warm|direct)$")
    instruction: str | None = Field(default=None, max_length=500)
    template_id: uuid.UUID | None = None


class EditIn(BaseModel):
    subject: str | None = Field(default=None, max_length=300)
    body: str | None = Field(default=None, max_length=5000)


class DecisionIn(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected|draft)$")
    reason: str | None = Field(default=None, max_length=500)


class DraftOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    contact_id: uuid.UUID | None
    contact_name: str | None
    contact_title: str | None
    channel: str
    subject: str | None
    body: str
    basis: list[Any]
    warnings: list[Any]
    versions: list[Any]
    edited: bool
    status: str
    status_reason: str | None
    created_at: datetime
    decided_at: datetime | None
    opportunity_id: uuid.UUID | None


class DraftPage(BaseModel):
    items: list[DraftOut]
    total: int
    page: int
    page_size: int


def _out(d: OutreachDraft, company: str, contact: Contact | None) -> DraftOut:
    return DraftOut(id=d.id, company_id=d.company_id, company_name=company, contact_id=d.contact_id,
                    contact_name=contact.full_name if contact else None, contact_title=contact.title if contact else None,
                    channel=d.channel, subject=d.subject, body=d.body, basis=d.basis, warnings=d.warnings, versions=d.versions,
                    edited=d.edited, status=d.status, status_reason=d.status_reason, created_at=d.created_at, decided_at=d.decided_at,
                    opportunity_id=d.opportunity_id)


def _full(db: Session, d: OutreachDraft) -> DraftOut:
    return _out(d, db.get(Company, d.company_id).name, db.get(Contact, d.contact_id) if d.contact_id else None)


@router.post("/drafts", status_code=202, response_model=ResearchRunOut)
def create_draft(body: DraftIn, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)),
                 db: Session = Depends(get_db)) -> ResearchRunOut:
    """Write a draft for you to review. Runs in the worker. The message is never sent."""
    company, _ = svc.ensure_draftable(db, ctx, body.company_id, body.contact_id, body.channel)
    enforce_costly_action(db, ctx)
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.OUTREACH, status=RunStatus.QUEUED,
                      query=company.name[:400], created_by_user_id=ctx.user.id,
                      input={"company_id": str(company.id), "contact_id": str(body.contact_id) if body.contact_id else None,
                             "channel": body.channel, "tone": body.tone, "instruction": body.instruction,
                             "template_id": str(body.template_id) if body.template_id else None})
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return _run_out(run)


@router.get("/drafts", response_model=DraftPage)
def list_drafts(company_id: uuid.UUID | None = None, status: str | None = Query(default=None, pattern="^(draft|approved|rejected)$"),
                page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100),
                ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> DraftPage:
    q = db.query(OutreachDraft).filter(OutreachDraft.account_id == ctx.account.id, OutreachDraft.workspace_id == ctx.workspace.id)
    if company_id:
        q = q.filter(OutreachDraft.company_id == company_id)
    if status:
        q = q.filter(OutreachDraft.status == status)
    total = q.count()
    rows = q.order_by(OutreachDraft.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return DraftPage(items=[_full(db, r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/drafts/{draft_id}", response_model=DraftOut)
def get_draft(draft_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> DraftOut:
    return _full(db, svc.get_draft(db, ctx, draft_id))


@router.patch("/drafts/{draft_id}", response_model=DraftOut)
def edit_draft(draft_id: uuid.UUID, body: EditIn, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> DraftOut:
    """Change the wording. The earlier wording is kept, and an approved draft goes back to review."""
    return _full(db, svc.edit_draft(db, ctx, svc.get_draft(db, ctx, draft_id), body.subject, body.body))


@router.post("/drafts/{draft_id}/decision", response_model=DraftOut)
def decide(draft_id: uuid.UUID, body: DecisionIn, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> DraftOut:
    """Approve or reject a draft. Approval only marks it ready for you to use yourself; nothing is sent."""
    return _full(db, svc.decide_draft(db, ctx, svc.get_draft(db, ctx, draft_id), body.decision, body.reason))


@router.delete("/drafts/{draft_id}", status_code=204)
def delete_draft(draft_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_OUTREACH)), db: Session = Depends(get_db)) -> Response:
    db.delete(svc.get_draft(db, ctx, draft_id))
    db.commit()
    return Response(status_code=204)

"""Lightweight pipeline: status, owner, next action, manual follow-up date, notes and a change history.

"Contacted" is something a person records after acting outside ProspectOS; it is not proof that anything was sent.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.models.assistant import PipelineEvent, PipelineItem
from app.models.identity import Membership, User
from app.models.prospecting import Company, Contact
from app.services.access import accessible_workspaces

STATUSES = ("new", "researching", "qualified", "disqualified", "contacted", "opportunity", "won", "lost")
LABELS = {"new": "New", "researching": "Researching", "qualified": "Qualified", "disqualified": "Disqualified", "contacted": "Contacted",
          "opportunity": "Opportunity", "won": "Won", "lost": "Lost"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _own(db: Session, ctx: AuthContext, model):
    return db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


def log(db: Session, ctx: AuthContext, item: PipelineItem, kind: str, summary: str, detail: dict | None = None) -> None:
    db.add(PipelineEvent(account_id=item.account_id, workspace_id=item.workspace_id, item_id=item.id, user_id=ctx.user.id, kind=kind,
                         summary=summary[:500], detail=detail or {}, created_at=_now()))


def get_item(db: Session, ctx: AuthContext, item_id: uuid.UUID) -> PipelineItem:
    row = _own(db, ctx, PipelineItem).filter(PipelineItem.id == item_id).first()
    if row is None:
        raise NotFoundError("Pipeline item not found")
    return row


def _check_owner(db: Session, ctx: AuthContext, user_id: uuid.UUID | None) -> None:
    """An owner must be someone who can actually open this workspace."""
    if user_id is None:
        return
    member = db.query(Membership).filter(Membership.account_id == ctx.account.id, Membership.user_id == user_id).first()
    if member is None:
        raise ValidationAppError("That person is not a member of this account.", code="not_a_member")
    key = member.role.key.value if hasattr(member.role.key, "value") else str(member.role.key)
    ids = {w.id for w in accessible_workspaces(db, account_id=ctx.account.id, user_id=user_id, role_key=key)}
    if ctx.workspace.id not in ids:
        raise ValidationAppError("That person cannot open this workspace, so they cannot own an item here.", code="owner_no_access")


def add_item(db: Session, ctx: AuthContext, company_id: uuid.UUID, contact_id: uuid.UUID | None, status: str, next_action: str | None,
             source: str = "manual", source_ref: str | None = None) -> PipelineItem:
    if status not in STATUSES:
        raise ValidationAppError("Unknown status.", code="bad_status")
    company = _own(db, ctx, Company).filter(Company.id == company_id).first()
    if company is None:
        raise NotFoundError("Company not found")
    if contact_id and _own(db, ctx, Contact).filter(Contact.id == contact_id, Contact.company_id == company_id).first() is None:
        raise NotFoundError("Person not found at this company")
    if _own(db, ctx, PipelineItem).filter(PipelineItem.company_id == company_id, PipelineItem.status.notin_(("won", "lost", "disqualified"))).first():
        raise ConflictError("This company is already in your pipeline.", code="already_in_pipeline")
    item = PipelineItem(account_id=ctx.account.id, workspace_id=ctx.workspace.id, company_id=company_id, contact_id=contact_id, status=status,
                        next_action=(next_action or "").strip()[:300] or None, owner_user_id=ctx.user.id, source=source, source_ref=source_ref,
                        created_by_user_id=ctx.user.id, contacted_at=_now() if status == "contacted" else None)
    db.add(item)
    db.flush()
    log(db, ctx, item, "created", f"Added {company.name} as {LABELS[status]}" + (" from an opportunity report" if source == "opportunity_report" else ""))
    db.commit()
    return item


def update_item(db: Session, ctx: AuthContext, item: PipelineItem, changes: dict) -> PipelineItem:
    if "status" in changes and changes["status"] != item.status:
        new = changes["status"]
        if new not in STATUSES:
            raise ValidationAppError("Unknown status.", code="bad_status")
        log(db, ctx, item, "status", f"Status: {LABELS[item.status]} → {LABELS[new]}", {"from": item.status, "to": new})
        if new == "contacted":
            item.contacted_at = _now()
        item.status = new
    if "owner_user_id" in changes and changes["owner_user_id"] != item.owner_user_id:
        _check_owner(db, ctx, changes["owner_user_id"])
        user = db.get(User, changes["owner_user_id"]) if changes["owner_user_id"] else None
        log(db, ctx, item, "owner", f"Owner: {user.email if user else 'unassigned'}")
        item.owner_user_id = changes["owner_user_id"]
    if "next_action" in changes and (changes["next_action"] or None) != item.next_action:
        item.next_action = (changes["next_action"] or "").strip()[:300] or None
        log(db, ctx, item, "next_action", f"Next action: {item.next_action or 'none'}")
    if "follow_up_on" in changes and changes["follow_up_on"] != item.follow_up_on:
        item.follow_up_on = changes["follow_up_on"]
        log(db, ctx, item, "follow_up", f"Follow-up date: {item.follow_up_on.date().isoformat() if item.follow_up_on else 'cleared'}")
    if "outcome" in changes and (changes["outcome"] or None) != item.outcome:
        item.outcome = (changes["outcome"] or "").strip()[:2000] or None
        log(db, ctx, item, "outcome", "Outcome note updated")
    if "notes" in changes and (changes["notes"] or None) != item.notes:
        item.notes = (changes["notes"] or "").strip()[:5000] or None
        log(db, ctx, item, "note", "Notes updated")
    db.commit()
    return item


def from_report(db: Session, ctx: AuthContext, report) -> PipelineItem | None:
    """Called when an opportunity report is accepted. Returns None if the company is already being worked."""
    try:
        return add_item(db, ctx, report.company_id, report.contact_id, "qualified", (report.report or {}).get("next_action"),
                        "opportunity_report", str(report.id))
    except ConflictError:
        return None

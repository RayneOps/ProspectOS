from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OwnershipMixin, TimestampMixin, UUIDMixin


class AssistantTask(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """One request to the assistant, kept as task history with its steps, sources and any actions it proposed."""

    __tablename__ = "assistant_tasks"
    __table_args__ = (Index("ix_assistant_tasks_ws_created", "workspace_id", "created_at"),)

    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    parent_task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    request: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)  # records the user pinned
    status: Mapped[str] = mapped_column(String(16), default="queued", nullable=False)  # queued|running|succeeded|failed|cancelled|needs_input
    intent: Mapped[str | None] = mapped_column(String(200))
    steps: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OutreachDraft(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """An editable message for the user to review. ProspectOS never sends it."""

    __tablename__ = "outreach_drafts"
    __table_args__ = (Index("ix_outreach_drafts_ws_status", "workspace_id", "status"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), index=True)
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("opportunity_reports.id", ondelete="SET NULL"))
    run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    channel: Mapped[str] = mapped_column(String(12), nullable=False)  # email|linkedin|whatsapp
    subject: Mapped[str | None] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    # Why each personal detail is there: [{"statement", "kind", "evidence", "url"}]
    basis: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    warnings: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    versions: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)  # earlier wordings, newest last
    edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="draft", nullable=False)  # draft|approved|rejected
    status_reason: Mapped[str | None] = mapped_column(Text)
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))


class PipelineItem(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """One company (and optionally one person) being worked through the lightweight pipeline."""

    __tablename__ = "pipeline_items"
    __table_args__ = (Index("ix_pipeline_items_ws_status", "workspace_id", "status"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), default="new", nullable=False)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    next_action: Mapped[str | None] = mapped_column(String(300))
    follow_up_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(Text)  # optional note when Won or Lost
    contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # recorded by a person; not proof of sending
    source: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)  # manual|opportunity_report
    source_ref: Mapped[str | None] = mapped_column(String(64))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))


class PipelineEvent(UUIDMixin, OwnershipMixin, Base):
    """Append-only history of what changed on a pipeline item and who changed it."""

    __tablename__ = "pipeline_events"
    __table_args__ = (Index("ix_pipeline_events_item", "item_id", "created_at"),)

    item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("pipeline_items.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(24), nullable=False)  # created|status|owner|next_action|follow_up|note|outcome
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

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

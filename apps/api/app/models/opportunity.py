from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OwnershipMixin, TimestampMixin, UUIDMixin


class OpportunityReport(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """One assessment of a company against an ICP. Reassessing adds a new row, so earlier reports stay readable."""

    __tablename__ = "opportunity_reports"
    __table_args__ = (Index("ix_opportunity_reports_ws_company_icp", "workspace_id", "company_id", "icp_id"),)

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    icp_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("icp_definitions.id", ondelete="SET NULL"), index=True)
    icp_version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"))
    run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    policy_version: Mapped[str] = mapped_column(String(16), default="v1", nullable=False)

    # The dimensions are stored separately and never merged into one number.
    company_fit: Mapped[str] = mapped_column(String(16), nullable=False)  # strong|partial|weak|unclear|excluded
    contact_fit: Mapped[str | None] = mapped_column(String(16))  # strong|partial|weak|unclear|gap
    likelihood: Mapped[str] = mapped_column(String(24), nullable=False)  # high|moderate|possible|low|cannot_assess
    data_confidence: Mapped[str] = mapped_column(String(8), nullable=False)  # high|medium|low
    report: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    decision: Mapped[str] = mapped_column(String(16), default="open", nullable=False)  # open|accepted|rejected|research_more
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OwnershipMixin, TimestampMixin, UUIDMixin


class SavedSearch(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """A reusable description of the companies the user wants. Rerun by hand; nothing runs on a schedule."""

    __tablename__ = "saved_searches"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    icp_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("icp_definitions.id", ondelete="SET NULL"), index=True)
    # {"query": str, "countries": [str], "industries": [str], "keywords": [str], "exclusions": [str]}
    criteria: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    run_count: Mapped[int] = mapped_column(default=0, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))


class CompanyCandidate(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """A company that was found or imported but not yet accepted. Candidates are never presented as verified facts."""

    __tablename__ = "company_candidates"
    __table_args__ = (
        Index("uq_company_candidates_ws_domain", "workspace_id", "domain_normalized", unique=True,
              postgresql_where=text("domain_normalized IS NOT NULL")),
        Index("ix_company_candidates_ws_state", "workspace_id", "state"),
    )

    search_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("saved_searches.id", ondelete="SET NULL"), index=True)
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="SET NULL"), index=True)
    found_in_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))

    name: Mapped[str] = mapped_column(String(240), nullable=False)
    domain_normalized: Mapped[str | None] = mapped_column(String(255))
    website_url: Mapped[str | None] = mapped_column(String(2048))
    description: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str | None] = mapped_column(String(120))
    industry: Mapped[str | None] = mapped_column(String(160))
    employee_range: Mapped[str | None] = mapped_column(String(80))

    source_provider: Mapped[str] = mapped_column(String(80), nullable=False)  # csv_import | website_public | brave_search | ...
    source_url: Mapped[str | None] = mapped_column(String(2048))
    # user_provided | website_confirmed | unconfirmed
    verification_status: Mapped[str] = mapped_column(String(24), default="unconfirmed", nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    # Field-level provenance: [{"field", "value", "quote", "url"}]. Only quotes found in the fetched text are kept.
    evidence: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    unverified: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    fit: Mapped[str | None] = mapped_column(String(16))  # strong | partial | weak | unclear (only with an ICP)
    fit_reasons: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    state: Mapped[str] = mapped_column(String(16), default="new", nullable=False)  # new | saved | excluded
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OwnershipMixin, TimestampMixin, UUIDMixin
from app.models.enums import (
    BusinessProfileStatus,
    IcpStatus,
    ResearchType,
    RunStatus,
)
from app.models.identity import enum_column


class BusinessProfile(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "business_profiles"
    __table_args__ = (Index("ix_business_profiles_ws_primary", "workspace_id", "is_primary"),)

    company_name: Mapped[str] = mapped_column(String(240), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(2048))
    description: Mapped[str | None] = mapped_column(Text)
    industry: Mapped[str | None] = mapped_column(String(160))
    products: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    services: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    target_markets: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    value_proposition: Mapped[str | None] = mapped_column(Text)
    differentiators: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    employee_range: Mapped[str | None] = mapped_column(String(80))
    country: Mapped[str | None] = mapped_column(String(120))
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[BusinessProfileStatus] = mapped_column(
        enum_column(BusinessProfileStatus, 24),
        default=BusinessProfileStatus.DRAFT,
        nullable=False,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extracted_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class ResearchRun(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "research_runs"
    __table_args__ = (
        Index("ix_research_runs_ws_type_created", "workspace_id", "research_type", "created_at"),
    )

    research_type: Mapped[ResearchType] = mapped_column(enum_column(ResearchType, 32), nullable=False)
    status: Mapped[RunStatus] = mapped_column(
        enum_column(RunStatus, 24), default=RunStatus.QUEUED, nullable=False
    )
    query: Mapped[str | None] = mapped_column(Text)
    input: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_runs.id", ondelete="SET NULL")
    )
    background_task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("background_tasks.id", ondelete="SET NULL")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class ResearchSource(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "research_sources"
    __table_args__ = (
        UniqueConstraint("research_run_id", "content_hash", name="uq_research_sources_run_hash"),
    )

    research_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    title: Mapped[str | None] = mapped_column(String(500))
    publisher: Mapped[str | None] = mapped_column(String(240))
    source_type: Mapped[str] = mapped_column(String(60), default="website", nullable=False)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict, nullable=False)


class ResearchFinding(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "research_findings"
    __table_args__ = (Index("ix_research_findings_run", "research_run_id", "created_at"),)

    research_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("research_sources.id", ondelete="SET NULL")
    )
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    is_inference: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict, nullable=False)


class Competitor(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "competitors"
    __table_args__ = (
        UniqueConstraint("workspace_id", "website_url", name="uq_competitors_ws_website"),
    )

    name: Mapped[str] = mapped_column(String(240), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(2048))
    description: Mapped[str | None] = mapped_column(Text)
    positioning: Mapped[str | None] = mapped_column(Text)
    strengths: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    weaknesses: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("research_sources.id", ondelete="SET NULL")
    )
    research_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("research_runs.id", ondelete="SET NULL")
    )


class IcpDefinition(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "icp_definitions"
    __table_args__ = (Index("ix_icp_definitions_ws_status", "workspace_id", "status"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[IcpStatus] = mapped_column(
        enum_column(IcpStatus, 24), default=IcpStatus.DRAFT, nullable=False
    )
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class IcpVersion(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "icp_versions"
    __table_args__ = (
        UniqueConstraint("icp_id", "version_number", name="uq_icp_versions_icp_number"),
    )

    icp_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("icp_definitions.id", ondelete="CASCADE"), index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text)
    evidence_finding_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class MarketSegment(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "market_segments"

    icp_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("icp_definitions.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    criteria: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    size_estimate: Mapped[int | None] = mapped_column(Integer)
    priority: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)


class BuyingSignal(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "buying_signals"
    __table_args__ = (Index("ix_buying_signals_ws_detected", "workspace_id", "detected_at"),)

    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    signal_type: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("research_sources.id", ondelete="SET NULL")
    )
    strength: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    detected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict, nullable=False)


class KnowledgeItem(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    """Material the user supplied about their business: a note, a text file, or a public web page they pointed to."""

    __tablename__ = "knowledge_items"
    __table_args__ = (UniqueConstraint("workspace_id", "content_hash", name="uq_knowledge_items_ws_hash"),)

    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # note | file | url
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    source_name: Mapped[str | None] = mapped_column(String(240))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

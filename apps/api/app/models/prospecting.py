from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OwnershipMixin, TimestampMixin, UUIDMixin
from app.models.enums import EnrichmentStatus, LeadStatus, VerificationStatus
from app.models.identity import enum_column


class Company(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "companies"
    __table_args__ = (
        Index(
            "uq_companies_ws_domain",
            "workspace_id",
            "domain_normalized",
            unique=True,
            postgresql_where=text("domain_normalized IS NOT NULL"),
        ),
        Index("ix_companies_ws_name", "workspace_id", "name"),
    )

    name: Mapped[str] = mapped_column(String(240), nullable=False)
    domain_normalized: Mapped[str | None] = mapped_column(String(255))
    website_url: Mapped[str | None] = mapped_column(String(2048))
    linkedin_url: Mapped[str | None] = mapped_column(String(2048))
    industry: Mapped[str | None] = mapped_column(String(160))
    employee_count: Mapped[int | None] = mapped_column(Integer)
    employee_range: Mapped[str | None] = mapped_column(String(80))
    revenue_range: Mapped[str | None] = mapped_column(String(80))
    country: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    technologies: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    source_provider: Mapped[str] = mapped_column(String(80), default="manual", nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(String(2048))
    data_freshness_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class Contact(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "contacts"
    __table_args__ = (
        Index(
            "uq_contacts_ws_email",
            "workspace_id",
            "email_normalized",
            unique=True,
            postgresql_where=text("email_normalized IS NOT NULL"),
        ),
        Index("ix_contacts_company", "company_id"),
        Index("ix_contacts_ws_last_name", "workspace_id", "last_name"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    first_name: Mapped[str | None] = mapped_column(String(120))
    last_name: Mapped[str | None] = mapped_column(String(120))
    full_name: Mapped[str] = mapped_column(String(240), nullable=False)
    title: Mapped[str | None] = mapped_column(String(240))
    seniority: Mapped[str | None] = mapped_column(String(80))
    department: Mapped[str | None] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(320))
    email_normalized: Mapped[str | None] = mapped_column(String(320))
    linkedin_url: Mapped[str | None] = mapped_column(String(2048))
    phone: Mapped[str | None] = mapped_column(String(80))
    country: Mapped[str | None] = mapped_column(String(120))
    source_provider: Mapped[str] = mapped_column(String(80), default="manual", nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(String(2048))
    data_freshness_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="active", nullable=False)
    # verified | publicly_listed | provider_unverified | inferred | unknown | conflicting. "outdated" is worked out
    # from data_freshness_at when the record is read. Syntax or domain checks never make an address "verified".
    email_state: Mapped[str] = mapped_column(String(24), default="unknown", server_default="unknown", nullable=False)
    # Where each field came from: {"title": {"source", "url", "quote", "retrieved_at", "inferred"}, ...}
    field_provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False)
    # Evidence that the person works at the company: [{"quote", "url", "retrieved_at"}]
    association: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False)
    # Disagreements between sources, kept for the user to settle: [{"field", "existing", "incoming", "source", "seen_at"}]
    conflicts: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False)
    suppressed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suppression_reason: Mapped[str | None] = mapped_column(String(40))
    notes: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False)


class Lead(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint("workspace_id", "contact_id", name="uq_leads_ws_contact"),
        Index("ix_leads_ws_status", "workspace_id", "status"),
        Index("ix_leads_ws_score", "workspace_id", "score"),
    )

    contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    icp_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("icp_definitions.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[LeadStatus] = mapped_column(
        enum_column(LeadStatus, 32), default=LeadStatus.NEW, nullable=False
    )
    score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    qualification_status: Mapped[str | None] = mapped_column(String(40))
    qualification_reason: Mapped[str | None] = mapped_column(Text)
    source_provider: Mapped[str] = mapped_column(String(80), default="manual", nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255))
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LeadList(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "lead_lists"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class LeadListMember(Base):
    __tablename__ = "lead_list_members"

    lead_list_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lead_lists.id", ondelete="CASCADE"),
        primary_key=True,
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    added_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class EnrichmentRecord(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "enrichment_records"
    __table_args__ = (
        CheckConstraint(
            "(company_id IS NOT NULL) <> (contact_id IS NOT NULL)",
            name="one_target",
        ),
    )

    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    enrichment_type: Mapped[str] = mapped_column(String(60), default="company", nullable=False)
    status: Mapped[EnrichmentStatus] = mapped_column(
        enum_column(EnrichmentStatus, 24), default=EnrichmentStatus.PENDING, nullable=False
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    cost_amount: Mapped[float | None] = mapped_column(Numeric(14, 4))
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)


class VerificationRecord(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "verification_records"

    contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[VerificationStatus] = mapped_column(
        enum_column(VerificationStatus, 24), default=VerificationStatus.UNKNOWN, nullable=False
    )
    reason: Mapped[str | None] = mapped_column(String(255))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cost_amount: Mapped[float | None] = mapped_column(Numeric(14, 4))


class QualificationResult(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "qualification_results"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    icp_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("icp_definitions.id", ondelete="SET NULL")
    )
    score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    verdict: Mapped[str] = mapped_column(String(40), nullable=False)
    criteria: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(String(160))


class LeadScore(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "lead_scores"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    components: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

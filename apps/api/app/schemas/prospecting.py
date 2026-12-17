from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CompanyIn(BaseModel):
    name: str | None = Field(default=None, max_length=240)
    domain: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    country: str | None = Field(default=None, max_length=120)
    industry: str | None = Field(default=None, max_length=160)
    employee_range: str | None = Field(default=None, max_length=80)
    source_provider: str = Field(default="manual", pattern="^(manual|website_public|companies_house)$")
    source_ref: str | None = Field(default=None, max_length=255)
    source_url: str | None = Field(default=None, max_length=2048)


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    domain_normalized: str | None
    website_url: str | None
    description: str | None
    industry: str | None
    country: str | None
    linkedin_url: str | None
    source_provider: str
    source_url: str | None
    data_freshness_at: datetime | None
    created_at: datetime


class ContactIn(BaseModel):
    company_id: uuid.UUID
    full_name: str = Field(..., min_length=1, max_length=240)
    email: str | None = Field(default=None, max_length=320)
    title: str | None = Field(default=None, max_length=240)
    linkedin_url: str | None = Field(default=None, max_length=2048)


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    full_name: str
    title: str | None
    email: str | None
    linkedin_url: str | None
    source_provider: str
    source_url: str | None
    data_freshness_at: datetime | None
    raw_data: dict[str, Any]


class DiscoverIn(BaseModel):
    provider: str = Field(..., pattern="^(website_public|hunter)$")


class DiscoverOut(BaseModel):
    provider: str
    contacts_added: int
    contacts_existing: int
    company: CompanyOut


class RegistrySearchIn(BaseModel):
    query: str = Field(..., min_length=2, max_length=200)


class RegistryCandidate(BaseModel):
    name: str
    country: str | None
    description: str | None
    source_provider: str
    source_ref: str | None
    source_url: str | None


class LeadIn(BaseModel):
    contact_id: uuid.UUID
    icp_id: uuid.UUID | None = None


class LeadOut(BaseModel):
    id: uuid.UUID
    status: str
    score: float | None
    icp_id: uuid.UUID | None
    contact: ContactOut
    company: CompanyOut
    created_at: datetime


class ListIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)


class ListMembersIn(BaseModel):
    lead_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=200)


class ListOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    member_count: int
    created_at: datetime

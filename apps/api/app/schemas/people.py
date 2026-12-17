from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class PersonOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    full_name: str
    title: str | None
    seniority: str | None
    function: str | None
    email: str | None
    email_state: str
    is_generic_address: bool
    linkedin_url: str | None
    source_provider: str
    source_url: str | None
    data_freshness_at: datetime | None
    provenance: dict[str, Any]
    association: list[Any]
    conflicts: list[Any]
    role_relevance: str | None
    role_relevance_reason: str | None
    suppressed: bool
    suppression_reason: str | None
    notes: str | None = None
    tags: list[str] = []


class PeoplePage(BaseModel):
    items: list[PersonOut]
    total: int
    page: int
    page_size: int


class DiscoverPeople(BaseModel):
    company_id: uuid.UUID


class CsvPreview(BaseModel):
    csv_text: str = Field(..., min_length=1, max_length=600_000)


class CsvContacts(BaseModel):
    csv_text: str = Field(..., min_length=1, max_length=600_000)
    mapping: dict[str, str]
    company_id: uuid.UUID | None = None


class ResolveConflict(BaseModel):
    choice: str = Field(..., pattern="^(existing|incoming)$")


class Suppress(BaseModel):
    reason: str = Field(default="objection", max_length=24)

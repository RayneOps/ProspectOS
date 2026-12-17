from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class Criteria(BaseModel):
    query: str = Field(default="", max_length=400)
    countries: list[str] = Field(default_factory=list, max_length=20)
    industries: list[str] = Field(default_factory=list, max_length=20)
    keywords: list[str] = Field(default_factory=list, max_length=20)
    exclusions: list[str] = Field(default_factory=list, max_length=20)


class SearchCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    icp_id: uuid.UUID | None = None
    criteria: Criteria | None = None  # taken from the ICP when omitted


class SearchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    criteria: Criteria | None = None


class SearchOut(BaseModel):
    id: uuid.UUID
    name: str
    icp_id: uuid.UUID | None
    criteria: Criteria
    last_run_at: datetime | None
    last_run_id: uuid.UUID | None
    run_count: int
    created_at: datetime


class FromUrls(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=10)
    search_id: uuid.UUID | None = None
    icp_id: uuid.UUID | None = None


class CsvImport(BaseModel):
    csv_text: str = Field(..., min_length=1, max_length=600_000)
    search_id: uuid.UUID | None = None


class CandidateOut(BaseModel):
    id: uuid.UUID
    search_id: uuid.UUID | None
    company_id: uuid.UUID | None
    found_in_run_id: uuid.UUID | None
    name: str
    domain: str | None
    website_url: str | None
    description: str | None
    country: str | None
    city: str | None
    industry: str | None
    employee_range: str | None
    source_provider: str
    source_url: str | None
    verification_status: str
    confidence: float | None
    evidence: list[Any]
    unverified: dict[str, Any]
    fit: str | None
    fit_reasons: list[Any]
    state: str
    first_seen_at: datetime
    last_seen_at: datetime


class CandidatePage(BaseModel):
    items: list[CandidateOut]
    total: int
    page: int
    page_size: int


class CandidateUpdate(BaseModel):
    state: str = Field(..., pattern="^(new|saved|excluded)$")

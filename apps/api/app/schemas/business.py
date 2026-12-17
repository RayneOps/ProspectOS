from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeWebsiteRequest(BaseModel):
    website_url: str = Field(..., min_length=3, max_length=2048)
    company_name: str | None = Field(default=None, max_length=240)


class BusinessProfileUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    industry: str | None = Field(default=None, max_length=160)
    products: list[str] | None = Field(default=None, max_length=30)
    services: list[str] | None = Field(default=None, max_length=30)
    target_markets: list[str] | None = Field(default=None, max_length=30)
    value_proposition: str | None = Field(default=None, max_length=4000)
    differentiators: list[str] | None = Field(default=None, max_length=30)
    employee_range: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=120)


class ProfileSuggestion(BaseModel):
    value: str | list[str]
    found_on_site: bool
    quote: str | None = None


class BusinessProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_name: str
    website_url: str | None
    description: str | None
    industry: str | None
    products: list[str]
    services: list[str]
    target_markets: list[str]
    value_proposition: str | None
    differentiators: list[str]
    employee_range: str | None
    country: str | None
    confidence: float
    status: str
    is_primary: bool
    analysis_mode: str | None = None
    # Where each field's value came from: found_on_site, ai_summary or edited_by_you.
    field_status: dict[str, str] = Field(default_factory=dict)
    field_quotes: dict[str, str] = Field(default_factory=dict)
    # Proposed values that were not applied: unsupported by the pages, or differing from your own.
    suggestions: dict[str, ProfileSuggestion] = Field(default_factory=dict)
    # When the user confirmed the profile (the last time they reviewed it as a whole).
    confirmed_at: datetime | None = None
    updated_at: datetime


class ResearchRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    research_type: str
    status: str
    summary: str | None
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class ResearchSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    url: str
    title: str | None
    publisher: str | None
    retrieved_at: datetime | None
    excerpt: str | None
    confidence: float


class ResearchFindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    statement: str
    evidence: str | None
    source_id: uuid.UUID | None
    confidence: float
    is_inference: bool


class ResearchRunDetail(ResearchRunOut):
    sources: list[ResearchSourceOut]
    findings: list[ResearchFindingOut]


class AnalyzeResponse(BaseModel):
    profile: BusinessProfileOut
    run: ResearchRunOut


class ProfileResponse(BaseModel):
    profile: BusinessProfileOut | None
    latest_run: ResearchRunOut | None

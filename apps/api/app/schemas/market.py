from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.business import ResearchRunOut


class CompetitorCreate(BaseModel):
    website_url: str = Field(..., min_length=3, max_length=2048)
    name: str | None = Field(default=None, max_length=240)


class CompetitorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    website_url: str | None
    description: str | None
    positioning: str | None
    strengths: list[str]
    weaknesses: list[str]
    research_run_id: uuid.UUID | None
    created_at: datetime


class CompetitorCreated(BaseModel):
    competitor: CompetitorOut
    run: ResearchRunOut


class SegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    criteria: dict[str, Any]
    priority: int
    status: str


class SegmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    priority: int | None = Field(default=None, ge=1, le=5)
    status: str | None = Field(default=None, pattern="^(draft|accepted|rejected)$")


class IcpContent(BaseModel):
    summary: str = Field(default="", max_length=2000)
    industries: list[str] = Field(default_factory=list, max_length=30)
    company_sizes: list[str] = Field(default_factory=list, max_length=30)
    regions: list[str] = Field(default_factory=list, max_length=30)
    buyer_roles: list[str] = Field(default_factory=list, max_length=30)
    pain_points: list[str] = Field(default_factory=list, max_length=30)
    buying_triggers: list[str] = Field(default_factory=list, max_length=30)
    exclusions: list[str] = Field(default_factory=list, max_length=30)


class IcpCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    content: IcpContent


class IcpGenerate(BaseModel):
    name: str | None = Field(default=None, max_length=200)


class IcpVersionCreate(BaseModel):
    content: IcpContent
    rationale: str | None = Field(default=None, max_length=2000)


class IcpStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(draft|active|archived)$")


class IcpVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version_number: int
    content: dict[str, Any]
    rationale: str | None
    evidence_finding_ids: list[str]
    created_at: datetime


class IcpOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    status: str
    current_version_number: int
    current: IcpVersionOut | None
    updated_at: datetime


class IcpDetail(IcpOut):
    versions: list[IcpVersionOut]

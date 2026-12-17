from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class KnowledgeCreate(BaseModel):
    kind: str = Field(..., pattern="^(note|file|url)$")
    title: str | None = Field(default=None, max_length=240)
    content: str | None = Field(default=None, max_length=200_000)  # notes and files
    filename: str | None = Field(default=None, max_length=240)  # files
    url: str | None = Field(default=None, max_length=2048)  # public web pages


class KnowledgeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    content: str | None = Field(default=None, min_length=1, max_length=200_000)


class KnowledgeOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    preview: str
    char_count: int
    source_url: str | None
    source_name: str | None
    retrieved_at: datetime | None
    created_at: datetime


class KnowledgeDetail(KnowledgeOut):
    content: str

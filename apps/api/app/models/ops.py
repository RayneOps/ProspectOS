from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OwnershipMixin, TimestampMixin, UUIDMixin, enum_column
from app.models.enums import TaskStatus


class BackgroundTask(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "background_tasks"
    __table_args__ = (
        Index("ix_background_tasks_status_created", "status", "created_at"),
    )

    task_type: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        enum_column(TaskStatus, 24), default=TaskStatus.QUEUED, nullable=False
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    schedule_for_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    result_summary: Mapped[dict[str, Any]] = mapped_column("result", JSONB, default=dict, nullable=False)
    request_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)


class TaskQueue(UUIDMixin, OwnershipMixin, TimestampMixin, Base):
    __tablename__ = "task_queue"

    task_type: Mapped[str] = mapped_column(String(80), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        enum_column(TaskStatus, 24), default=TaskStatus.QUEUED, nullable=False
    )
    scheduled_for_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class OpsConfig(Base):
    __tablename__ = "ops_config"

    config_key: Mapped[str] = mapped_column(String(120), primary_key=True)
    config_value: Mapped[str] = mapped_column(Text, nullable=False)
    config_type: Mapped[str] = mapped_column(String(32), nullable=False, default="string")
    description: Mapped[str | None] = mapped_column(Text)


class OpsLog(Base):
    __tablename__ = "ops_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    module: Mapped[str | None] = mapped_column(String(120))
    context: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

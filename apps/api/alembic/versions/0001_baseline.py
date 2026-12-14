"""Baseline schema.

Creates every table the models define as they stand today. Later changes must be new revisions
(`alembic revision --autogenerate -m "..."`), reviewed before they are applied.

Revision ID: 0001_baseline
Revises:
"""
from __future__ import annotations

from alembic import op

from app.db.base import Base
from app.models import *  # noqa: F401,F403  (registers every table on Base.metadata)

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import AuthContext
from app.core.errors import ForbiddenError, RateLimitedError
from app.models.intelligence import ResearchRun


def _since() -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=1)


def runs_used(db: Session, account_id=None) -> int:
    query = db.query(func.count(ResearchRun.id)).filter(ResearchRun.created_at >= _since())
    if account_id is not None:
        query = query.filter(ResearchRun.account_id == account_id)
    return int(query.scalar() or 0)


def ensure_beta_approved(ctx: AuthContext) -> None:
    status = ctx.account.beta_status
    if status == "suspended":
        raise ForbiddenError("This account's access to research and AI actions has been suspended.", code="beta_suspended")
    if settings.beta_require_approval and status != "approved":
        raise ForbiddenError(
            "Your account is waiting for beta approval. You can set up your profile and notes now; research and AI "
            "actions switch on once you are approved.", code="beta_approval_required")


def enforce_costly_action(db: Session, ctx: AuthContext) -> None:
    """Call before creating a research run: needs an approved account and room under the daily caps."""
    ensure_beta_approved(ctx)
    if runs_used(db, ctx.account.id) >= settings.quota_account_runs_per_day:
        raise RateLimitedError(
            f"Your account has used its {settings.quota_account_runs_per_day} research and AI actions for the last 24 hours. "
            "Try again later.", code="quota_exceeded")
    if runs_used(db) >= settings.quota_global_runs_per_day:
        raise RateLimitedError(
            "ProspectOS has reached its daily limit for research and AI actions during the beta. Try again tomorrow.",
            code="global_quota_exceeded")

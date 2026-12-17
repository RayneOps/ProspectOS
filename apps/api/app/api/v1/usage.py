from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import AuthContext, get_auth_context
from app.db.session import get_db
from app.services.quota import runs_used

router = APIRouter(prefix="/usage", tags=["usage"])


class UsageOut(BaseModel):
    beta_status: str
    runs_used_24h: int
    runs_limit_24h: int


@router.get("", response_model=UsageOut)
def usage(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> UsageOut:
    return UsageOut(beta_status=ctx.account.beta_status, runs_used_24h=runs_used(db, ctx.account.id),
                    runs_limit_24h=settings.quota_account_runs_per_day)

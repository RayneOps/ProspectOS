from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context
from app.db.session import get_db
from app.services import sources as svc

router = APIRouter(tags=["sources"])


@router.get("/coverage")
def coverage(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Country source research and what this workspace actually holds, by country."""
    return svc.coverage(db, ctx)


@router.get("/integrations")
def integrations(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict:
    """Provider status. Secrets are never returned: only whether a key is set."""
    return {"providers": svc.providers(db, ctx),
            "vocabulary": ["candidate", "researched", "approved", "configured", "mock-tested", "live-tested", "production-enabled"],
            "budget": "Approved recurring provider spend is $0 a month. No paid provider is activated without your approval."}

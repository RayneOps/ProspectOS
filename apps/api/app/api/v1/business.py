from __future__ import annotations

import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import NotFoundError
from app.core.permissions import MANAGE_INTELLIGENCE
from app.db.session import get_db
from app.models.enums import BusinessProfileStatus, ResearchType, RunStatus
from app.models.intelligence import BusinessProfile, ResearchFinding, ResearchRun, ResearchSource
from app.schemas.business import (
    AnalyzeResponse,
    AnalyzeWebsiteRequest,
    BusinessProfileOut,
    BusinessProfileUpdate,
    ProfileResponse,
    ResearchRunDetail,
    ResearchRunOut,
)
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action
from app.services.web_fetch import normalise_url

router = APIRouter(tags=["business"])


def _profile_out(profile: BusinessProfile) -> BusinessProfileOut:
    derived = ("status", "analysis_mode", "field_status", "field_quotes", "suggestions", "confirmed_at")
    data = {c: getattr(profile, c) for c in BusinessProfileOut.model_fields if c not in derived}
    extra = profile.extracted_data or {}
    return BusinessProfileOut.model_validate({
        **data, "status": profile.status.value, "analysis_mode": extra.get("mode"),
        "field_status": extra.get("field_status") or {}, "field_quotes": extra.get("field_quotes") or {},
        "suggestions": extra.get("suggestions") or {}, "confirmed_at": extra.get("confirmed_at"),
    })


def _run_out(run: ResearchRun) -> ResearchRunOut:
    return ResearchRunOut.model_validate(
        {**{c: getattr(run, c) for c in ResearchRunOut.model_fields if c not in ("status", "research_type")},
         "status": run.status.value, "research_type": run.research_type.value}
    )


def _primary_profile(db: Session, ctx: AuthContext) -> BusinessProfile | None:
    return (
        db.query(BusinessProfile)
        .filter(BusinessProfile.account_id == ctx.account.id, BusinessProfile.workspace_id == ctx.workspace.id,
                BusinessProfile.is_primary.is_(True))
        .first()
    )


@router.get("/business/profile", response_model=ProfileResponse)
def get_profile(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> ProfileResponse:
    profile = _primary_profile(db, ctx)
    if profile is None:
        return ProfileResponse(profile=None, latest_run=None)
    run = (
        db.query(ResearchRun)
        .filter(ResearchRun.account_id == ctx.account.id, ResearchRun.workspace_id == ctx.workspace.id,
                ResearchRun.research_type == ResearchType.WEBSITE)
        .order_by(ResearchRun.created_at.desc())
        .first()
    )
    return ProfileResponse(profile=_profile_out(profile), latest_run=_run_out(run) if run else None)


@router.post("/business/analyze", status_code=202, response_model=AnalyzeResponse)
def analyze_website(
    body: AnalyzeWebsiteRequest,
    background: BackgroundTasks,
    ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
    db: Session = Depends(get_db),
) -> AnalyzeResponse:
    url = normalise_url(body.website_url)
    host = urlsplit(url).hostname or url
    profile = _primary_profile(db, ctx)
    if profile is None:
        profile = BusinessProfile(
            account_id=ctx.account.id, workspace_id=ctx.workspace.id,
            company_name=(body.company_name or host).strip(), website_url=url,
            is_primary=True, status=BusinessProfileStatus.DRAFT, created_by_user_id=ctx.user.id,
        )
        db.add(profile)
    else:
        profile.website_url = url
        if body.company_name:
            profile.company_name = body.company_name.strip()
    db.flush()
    enforce_costly_action(db, ctx)
    run = ResearchRun(
        account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.WEBSITE,
        status=RunStatus.QUEUED, query=url, input={"business_profile_id": str(profile.id), "url": url},
        created_by_user_id=ctx.user.id,
    )
    db.add(run)
    db.commit()
    dispatch("research.website", run.id, "research", background)
    return AnalyzeResponse(profile=_profile_out(profile), run=_run_out(run))


@router.patch("/business/profile/{profile_id}", response_model=BusinessProfileOut)
def update_profile(
    profile_id: uuid.UUID,
    body: BusinessProfileUpdate,
    ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
    db: Session = Depends(get_db),
) -> BusinessProfileOut:
    profile = _owned_profile(db, ctx, profile_id)
    changed: list[str] = []
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field in ("company_name", "products", "services", "target_markets", "differentiators"):
            continue
        if getattr(profile, field) != value:
            setattr(profile, field, value)
            changed.append(field)
    if changed:
        _mark_user_fields(profile, changed)
    db.commit()
    return _profile_out(profile)


@router.post("/business/profile/{profile_id}/confirm", response_model=BusinessProfileOut)
def confirm_profile(
    profile_id: uuid.UUID,
    ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
    db: Session = Depends(get_db),
) -> BusinessProfileOut:
    profile = _owned_profile(db, ctx, profile_id)
    profile.status = BusinessProfileStatus.CONFIRMED
    profile.extracted_data = {**(profile.extracted_data or {}), "confirmed_at": datetime.now(timezone.utc).isoformat()}
    db.commit()
    return _profile_out(profile)


def _mark_user_fields(profile: BusinessProfile, fields: list[str]) -> None:
    """Remember what the user wrote, so a later analysis proposes changes instead of overwriting it."""
    extra = dict(profile.extracted_data or {})
    extra["user_fields"] = sorted(set(extra.get("user_fields") or []) | set(fields))
    extra["field_status"] = {**(extra.get("field_status") or {}), **dict.fromkeys(fields, "edited_by_you")}
    for key in ("field_quotes", "suggestions"):
        extra[key] = {k: v for k, v in (extra.get(key) or {}).items() if k not in fields}
    profile.extracted_data = extra


@router.delete("/business/profile/{profile_id}/suggestions/{field}", response_model=BusinessProfileOut)
def dismiss_suggestion(
    profile_id: uuid.UUID,
    field: str,
    ctx: AuthContext = Depends(require(MANAGE_INTELLIGENCE)),
    db: Session = Depends(get_db),
) -> BusinessProfileOut:
    profile = _owned_profile(db, ctx, profile_id)
    extra = dict(profile.extracted_data or {})
    extra["suggestions"] = {k: v for k, v in (extra.get("suggestions") or {}).items() if k != field}
    profile.extracted_data = extra
    db.commit()
    return _profile_out(profile)


def _owned_profile(db: Session, ctx: AuthContext, profile_id: uuid.UUID) -> BusinessProfile:
    profile = (
        db.query(BusinessProfile)
        .filter(BusinessProfile.id == profile_id, BusinessProfile.account_id == ctx.account.id,
                BusinessProfile.workspace_id == ctx.workspace.id)
        .first()
    )
    if profile is None:
        raise NotFoundError("Business profile not found")
    return profile


@router.get("/research/runs", response_model=list[ResearchRunOut])
def list_runs(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[ResearchRunOut]:
    runs = (
        db.query(ResearchRun)
        .filter(ResearchRun.account_id == ctx.account.id, ResearchRun.workspace_id == ctx.workspace.id)
        .order_by(ResearchRun.created_at.desc())
        .limit(50)
        .all()
    )
    return [_run_out(r) for r in runs]


@router.get("/research/runs/{run_id}", response_model=ResearchRunDetail)
def get_run(run_id: uuid.UUID, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> ResearchRunDetail:
    run = (
        db.query(ResearchRun)
        .filter(ResearchRun.id == run_id, ResearchRun.account_id == ctx.account.id,
                ResearchRun.workspace_id == ctx.workspace.id)
        .first()
    )
    if run is None:
        raise NotFoundError("Research run not found")
    sources = db.query(ResearchSource).filter(ResearchSource.research_run_id == run.id).all()
    findings = db.query(ResearchFinding).filter(ResearchFinding.research_run_id == run.id).order_by(ResearchFinding.created_at).all()
    base = _run_out(run).model_dump()
    return ResearchRunDetail(**base, sources=sources, findings=findings)  # type: ignore[arg-type]

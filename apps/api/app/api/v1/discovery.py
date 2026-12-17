from __future__ import annotations

import csv
import io
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.business import _run_out
from app.core.config import settings
from app.core.deps import AuthContext, get_auth_context, require
from app.core.errors import ConflictError, ValidationAppError
from app.core.permissions import MANAGE_PROSPECTING
from app.db.session import get_db
from app.models.discovery import CompanyCandidate, SavedSearch
from app.models.enums import ResearchType, RunStatus
from app.models.intelligence import ResearchRun
from app.schemas.business import ResearchRunOut
from app.schemas.discovery import (
    CandidateOut, CandidatePage, CandidateUpdate, Criteria, CsvImport, FromUrls, SearchCreate, SearchOut, SearchUpdate,
)
from app.services import discovery as svc
from app.services.jobs import dispatch
from app.services.quota import enforce_costly_action
from app.services.search_providers import get_search_provider, require_search_provider
from app.services.web_fetch import normalise_url

router = APIRouter(prefix="/discovery", tags=["discovery"])


def _search_out(row: SavedSearch) -> SearchOut:
    return SearchOut(id=row.id, name=row.name, icp_id=row.icp_id, criteria=Criteria(**(row.criteria or {})),
                     last_run_at=row.last_run_at, last_run_id=row.last_run_id, run_count=row.run_count, created_at=row.created_at)


def _cand_out(c: CompanyCandidate) -> CandidateOut:
    return CandidateOut(
        id=c.id, search_id=c.search_id, company_id=c.company_id, found_in_run_id=c.found_in_run_id, name=c.name,
        domain=c.domain_normalized, website_url=c.website_url, description=c.description, country=c.country, city=c.city,
        industry=c.industry, employee_range=c.employee_range, source_provider=c.source_provider, source_url=c.source_url,
        verification_status=c.verification_status, confidence=c.confidence, evidence=c.evidence or [],
        unverified=c.unverified or {}, fit=c.fit, fit_reasons=c.fit_reasons or [], state=c.state,
        first_seen_at=c.first_seen_at, last_seen_at=c.last_seen_at)


@router.get("/status")
def status(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    provider = get_search_provider()
    return {
        "search_configured": provider is not None, "search_provider": provider.key if provider else None,
        "search_note": None if provider else
        "Web search is not set up. Import a CSV or paste company websites; each site is read and checked before it counts.",
        "max_pages_per_run": settings.discovery_max_pages_per_run, "csv_max_rows": settings.discovery_csv_max_rows,
    }


# ---- saved searches

@router.get("/searches", response_model=list[SearchOut])
def list_searches(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> list[SearchOut]:
    rows = svc._own(db, SavedSearch, ctx).order_by(SavedSearch.created_at.desc()).all()
    return [_search_out(r) for r in rows]


@router.post("/searches", status_code=201, response_model=SearchOut)
def create_search(body: SearchCreate, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                  db: Session = Depends(get_db)) -> SearchOut:
    criteria = body.criteria.model_dump() if body.criteria else None
    if body.icp_id:
        icp = svc.get_icp(db, ctx, body.icp_id)
        if criteria is None:
            criteria = svc.criteria_from_icp(icp, svc.current_version(db, icp))
    row = SavedSearch(account_id=ctx.account.id, workspace_id=ctx.workspace.id, name=body.name.strip(), icp_id=body.icp_id,
                      criteria=criteria or Criteria().model_dump(), created_by_user_id=ctx.user.id)
    db.add(row)
    db.commit()
    return _search_out(row)


@router.patch("/searches/{search_id}", response_model=SearchOut)
def update_search(search_id: uuid.UUID, body: SearchUpdate, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                  db: Session = Depends(get_db)) -> SearchOut:
    row = svc.get_search(db, ctx, search_id)
    if body.name is not None:
        row.name = body.name.strip()
    if body.criteria is not None:
        row.criteria = body.criteria.model_dump()
    db.commit()
    return _search_out(row)


@router.delete("/searches/{search_id}", status_code=204)
def delete_search(search_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                  db: Session = Depends(get_db)) -> Response:
    db.delete(svc.get_search(db, ctx, search_id))
    db.commit()
    return Response(status_code=204)


def _queue(db: Session, ctx: AuthContext, background: BackgroundTasks, query: str, options: dict) -> ResearchRunOut:
    enforce_costly_action(db, ctx)
    run = ResearchRun(account_id=ctx.account.id, workspace_id=ctx.workspace.id, research_type=ResearchType.DISCOVERY,
                      status=RunStatus.QUEUED, query=query[:400], input=options, created_by_user_id=ctx.user.id)
    db.add(run)
    db.commit()
    dispatch("research.execute", run.id, "research", background)
    return _run_out(run)


@router.post("/searches/{search_id}/run", status_code=202, response_model=ResearchRunOut)
def run_search(search_id: uuid.UUID, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
               db: Session = Depends(get_db)) -> ResearchRunOut:
    """Manual rerun. Needs a search provider; without one the user is told what to do instead."""
    row = svc.get_search(db, ctx, search_id)
    require_search_provider()
    if not (row.criteria or {}).get("query"):
        raise ValidationAppError("This search has no query. Add criteria first.", code="search_empty")
    return _queue(db, ctx, background, row.criteria["query"], {"search_id": str(row.id)})


# ---- candidates

@router.post("/candidates/from-urls", status_code=202, response_model=ResearchRunOut)
def from_urls(body: FromUrls, background: BackgroundTasks, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
              db: Session = Depends(get_db)) -> ResearchRunOut:
    urls = list(dict.fromkeys(normalise_url(u) for u in body.urls))  # rejects malformed addresses
    if body.search_id:
        svc.get_search(db, ctx, body.search_id)
    if body.icp_id:
        svc.get_icp(db, ctx, body.icp_id)
    options = {"urls": urls, **({"search_id": str(body.search_id)} if body.search_id else {}),
               **({"icp_id": str(body.icp_id)} if body.icp_id else {})}
    return _queue(db, ctx, background, f"{len(urls)} website(s)", options)


@router.post("/candidates/import-csv")
def import_csv(body: CsvImport, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)), db: Session = Depends(get_db)) -> dict:
    return svc.import_csv(db, ctx, body.csv_text, body.search_id)


def _filtered(db: Session, ctx: AuthContext, state, search_id, q, run_id):
    query = svc._own(db, CompanyCandidate, ctx)
    if state:
        query = query.filter(CompanyCandidate.state == state)
    if search_id:
        query = query.filter(CompanyCandidate.search_id == search_id)
    if run_id:
        query = query.filter(CompanyCandidate.found_in_run_id == run_id)
    if q:
        like = f"%{q.strip()[:100]}%"
        query = query.filter(or_(CompanyCandidate.name.ilike(like), CompanyCandidate.domain_normalized.ilike(like)))
    return query


@router.get("/candidates", response_model=CandidatePage)
def list_candidates(state: str | None = Query(default=None, pattern="^(new|saved|excluded)$"), search_id: uuid.UUID | None = None,
                    run_id: uuid.UUID | None = None, q: str | None = None, page: int = Query(default=1, ge=1),
                    page_size: int = Query(default=25, ge=1, le=100), ctx: AuthContext = Depends(get_auth_context),
                    db: Session = Depends(get_db)) -> CandidatePage:
    query = _filtered(db, ctx, state, search_id, q, run_id)
    total = query.count()
    rows = query.order_by(CompanyCandidate.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return CandidatePage(items=[_cand_out(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/candidates/export.csv")
def export_candidates(state: str | None = Query(default=None, pattern="^(new|saved|excluded)$"), search_id: uuid.UUID | None = None,
                      ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Response:
    rows = _filtered(db, ctx, state, search_id, None, None).order_by(CompanyCandidate.created_at.desc()).limit(5000).all()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["name", "website", "country", "city", "industry", "employee_range", "state", "verification",
                     "confidence", "fit", "source", "source_url", "first_seen"])
    for c in rows:
        writer.writerow([svc.csv_safe(v) for v in (
            c.name, c.website_url, c.country, c.city, c.industry, c.employee_range, c.state, c.verification_status,
            c.confidence, c.fit, c.source_provider, c.source_url, c.first_seen_at.date().isoformat())])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="candidates.csv"'})


@router.patch("/candidates/{candidate_id}", response_model=CandidateOut)
def update_candidate(candidate_id: uuid.UUID, body: CandidateUpdate, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                     db: Session = Depends(get_db)) -> CandidateOut:
    item = svc.get_candidate(db, ctx, candidate_id)
    if body.state == "saved":
        svc.save_candidate(db, ctx, item)
    else:
        if item.company_id and body.state != "saved":
            raise ConflictError("This company is already saved to your companies list", code="already_saved")
        item.state = body.state
        db.commit()
    return _cand_out(item)


@router.delete("/candidates/{candidate_id}", status_code=204)
def delete_candidate(candidate_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_PROSPECTING)),
                     db: Session = Depends(get_db)) -> Response:
    item = svc.get_candidate(db, ctx, candidate_id)
    if item.state == "saved":
        raise ConflictError("Saved candidates are kept; remove the company instead", code="already_saved")
    db.delete(item)
    db.commit()
    return Response(status_code=204)

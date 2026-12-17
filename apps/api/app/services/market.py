from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from app.ai.structured import UNTRUSTED_RULE, ai_configured, record_ai_usage, structured_completion, untrusted
from app.core.errors import AppError, ProviderNotConfiguredError
from app.models.enums import ResearchType, RunStatus
from app.models.intelligence import BusinessProfile, Competitor, MarketSegment, ResearchRun, ResearchSource
from app.services.knowledge import knowledge_block
from app.services.web_fetch import fetch_page
from app.services.website_analysis import parse_page


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _list(value: object, limit: int = 8) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:300] for v in value if isinstance(v, (str, int, float)) and str(v).strip()][:limit]


def business_context(profile: BusinessProfile) -> str:
    """Plain-text description of the business for prompts. Only fields the user or the analysis supplied."""
    lines = [f"Company: {profile.company_name}"]
    for label, value in (
        ("Website", profile.website_url), ("Description", profile.description), ("Industry", profile.industry),
        ("Value proposition", profile.value_proposition), ("Country", profile.country), ("Size", profile.employee_range),
    ):
        if value:
            lines.append(f"{label}: {value}")
    for label, items in (
        ("Products", profile.products), ("Services", profile.services),
        ("Target markets", profile.target_markets), ("Differentiators", profile.differentiators),
    ):
        if items:
            lines.append(f"{label}: " + "; ".join(items))
    return "\n".join(lines)


_COMPETITOR_SYSTEM = (
    "You summarise a competitor from its own website text. Use ONLY the text provided; never add outside knowledge. "
    "List strengths only when the page claims or shows them. List weaknesses ONLY when the page itself states a "
    "limitation; otherwise return an empty list. Reply with one JSON object: "
    '{"name": str|null, "description": str|null, "positioning": str|null, "strengths": [str], "weaknesses": [str]}.'
) + UNTRUSTED_RULE

_SEGMENT_SYSTEM = (
    "You propose market segments for a business, using only the business description and the competitor summaries "
    "provided. These are hypotheses for a human to review, not facts. Do not state market sizes or statistics. "
    'Reply with one JSON object: {"segments": [{"name": str, "description": str, "criteria": {"industries": [str], '
    '"company_sizes": [str], "regions": [str]}, "priority": 1-5, "rationale": str}]} with at most 6 segments.'
) + UNTRUSTED_RULE


def run_competitor_research(db: Session, run: ResearchRun) -> None:
    competitor = db.get(Competitor, uuid.UUID(run.input["competitor_id"]))
    if competitor is None or competitor.workspace_id != run.workspace_id or not competitor.website_url:
        raise AppError("Competitor not found", code="not_found", status_code=404)

    fetched = fetch_page(competitor.website_url)
    page = parse_page(fetched.final_url, fetched.text)
    source = ResearchSource(
        account_id=run.account_id, workspace_id=run.workspace_id, research_run_id=run.id, url=page.url,
        title=page.title, publisher=urlsplit(page.url).hostname, source_type="competitor_website",
        retrieved_at=_now(), content_hash=hashlib.sha256(page.text.encode()).hexdigest(),
        excerpt=page.text[:1000], confidence=0.9,
    )
    db.add(source)
    db.flush()
    competitor.source_id, competitor.research_run_id = source.id, run.id

    if ai_configured():
        prompt = f"URL: {page.url}\n" + untrusted(
            f"Title: {page.title}\nDescription: {page.description}\nHeadings: {' | '.join(page.headings[:15])}\nText: {page.text}"
        )
        result = structured_completion(_COMPETITOR_SYSTEM, prompt, profile="research", max_tokens=1200)
        record_ai_usage(db, account_id=run.account_id, workspace_id=run.workspace_id, result=result, purpose="competitor_analysis")
        data = result.data
        competitor.description = (str(data.get("description") or "").strip()[:2000]) or page.description
        competitor.positioning = (str(data.get("positioning") or "").strip()[:2000]) or None
        competitor.strengths = _list(data.get("strengths"))
        competitor.weaknesses = _list(data.get("weaknesses"))
        run.summary = f"Summarised {urlsplit(page.url).hostname} from its own website."
    else:
        competitor.description = page.description
        run.summary = "AI analysis is not configured, so only the page description was captured."
    run.status, run.completed_at = RunStatus.SUCCEEDED, _now()
    db.commit()


def run_segment_research(db: Session, run: ResearchRun) -> None:
    if not ai_configured():
        raise ProviderNotConfiguredError("AI is not configured, so segments cannot be proposed", code="provider_not_configured")
    profile = (
        db.query(BusinessProfile)
        .filter(BusinessProfile.workspace_id == run.workspace_id, BusinessProfile.is_primary.is_(True)).first()
    )
    if profile is None:
        raise AppError("Add your website and build a business profile first", code="profile_required", status_code=409)
    competitors = db.query(Competitor).filter(Competitor.workspace_id == run.workspace_id).limit(10).all()
    comp_text = "\n".join(f"- {c.name}: {c.positioning or c.description or 'no summary'}" for c in competitors) or "None provided"
    result = structured_completion(
        _SEGMENT_SYSTEM,
        f"{business_context(profile)}\n\nCompetitors:\n{untrusted(comp_text)}"
        + knowledge_block(db, account_id=run.account_id, workspace_id=run.workspace_id),
        profile="reasoning", max_tokens=2000
    )
    record_ai_usage(db, account_id=run.account_id, workspace_id=run.workspace_id, result=result, purpose="segment_proposal")
    created = 0
    for item in (result.data.get("segments") if isinstance(result.data.get("segments"), list) else [])[:6]:
        if not isinstance(item, dict) or not str(item.get("name") or "").strip():
            continue
        criteria = item.get("criteria") if isinstance(item.get("criteria"), dict) else {}
        priority = item.get("priority") if isinstance(item.get("priority"), int) else 3
        db.add(MarketSegment(
            account_id=run.account_id, workspace_id=run.workspace_id, name=str(item["name"]).strip()[:200],
            description=str(item.get("description") or "").strip()[:2000] or None,
            criteria={
                "industries": _list(criteria.get("industries")), "company_sizes": _list(criteria.get("company_sizes")),
                "regions": _list(criteria.get("regions")), "basis": "inference",
                "rationale": str(item.get("rationale") or "").strip()[:1000],
            },
            priority=min(max(priority, 1), 5), status="draft",
        ))
        created += 1
    run.summary = f"Proposed {created} segment(s). These are hypotheses to review, not measured markets."
    run.status, run.completed_at = RunStatus.SUCCEEDED, _now()
    db.commit()


def _fail_task(db: Session, run: ResearchRun, message: str) -> None:
    if run.research_type == ResearchType.ASSISTANT:
        from app.services.assistant import mark_failed

        mark_failed(db, run, message)


def execute_research(db: Session, run_id: uuid.UUID) -> None:
    """Run a queued competitor or segmentation run. A run that is not QUEUED is left alone (idempotent)."""
    run = db.get(ResearchRun, run_id)
    if run is None or run.status != RunStatus.QUEUED:
        return
    run.status, run.started_at = RunStatus.RUNNING, _now()
    db.commit()
    try:
        if run.research_type == ResearchType.COMPETITOR:
            run_competitor_research(db, run)
        elif run.research_type == ResearchType.SEGMENTATION:
            run_segment_research(db, run)
        elif run.research_type == ResearchType.ASSISTANT:
            from app.services.assistant import run_task

            run_task(db, run)
        elif run.research_type == ResearchType.OUTREACH:
            from app.services.outreach import run_draft

            run_draft(db, run)
        elif run.research_type == ResearchType.OPPORTUNITY:
            from app.services.opportunity import run_assessment

            run_assessment(db, run)
        elif run.research_type == ResearchType.CONTACTS:
            from app.services.people import run_contact_discovery

            run_contact_discovery(db, run)
        elif run.research_type == ResearchType.DISCOVERY:
            from app.services.discovery import run_discovery

            run_discovery(db, run)
        elif run.research_type == ResearchType.ICP:
            from app.services.icp import generate_icp_for_run

            generate_icp_for_run(db, run)
        else:
            raise AppError("Unsupported research type", code="unsupported")
    except AppError as exc:
        db.rollback()
        run = db.get(ResearchRun, run_id)
        run.status, run.error, run.completed_at = RunStatus.FAILED, exc.message, _now()
        db.commit()
        _fail_task(db, run, exc.message)
    except Exception:
        db.rollback()
        run = db.get(ResearchRun, run_id)
        run.status, run.error, run.completed_at = RunStatus.FAILED, "Research failed unexpectedly", _now()
        db.commit()
        _fail_task(db, run, "The request failed unexpectedly.")
        raise

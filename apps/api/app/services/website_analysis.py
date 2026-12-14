from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.ai.structured import ai_configured, record_ai_usage, structured_completion
from app.core.errors import AppError
from app.models.enums import BusinessProfileStatus, RunStatus
from app.models.intelligence import BusinessProfile, ResearchFinding, ResearchRun, ResearchSource
from app.services.web_fetch import fetch_page, normalise_url

_PAGE_HINTS = ("about", "product", "solution", "service", "pricing", "customer", "platform", "company", "who-we")
_MAX_EXTRA_PAGES = 3
_MAX_TEXT_PER_PAGE = 6000
_FINDING_CATEGORIES = {"offering", "audience", "value_proposition", "differentiator", "market", "other"}


@dataclass
class ParsedPage:
    url: str
    title: str | None
    description: str | None
    site_name: str | None
    headings: list[str]
    text: str
    links: list[str]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def parse_page(url: str, html: str) -> ParsedPage:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "template"]):
        tag.decompose()

    def meta(**attrs: str) -> str | None:
        node = soup.find("meta", attrs=attrs)
        value = node.get("content") if node else None
        return value.strip() if isinstance(value, str) and value.strip() else None

    title = soup.title.get_text(" ", strip=True) if soup.title else None
    headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"])][:30]
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:_MAX_TEXT_PER_PAGE]
    links = [urljoin(url, a["href"]) for a in soup.find_all("a", href=True)][:300]
    return ParsedPage(
        url=url,
        title=title,
        description=meta(name="description") or meta(property="og:description"),
        site_name=meta(property="og:site_name"),
        headings=[h for h in headings if h],
        text=text,
        links=links,
    )


def _pick_extra_pages(home: ParsedPage) -> list[str]:
    host = urlsplit(home.url).hostname
    chosen: list[str] = []
    for link in home.links:
        parts = urlsplit(link)
        if parts.hostname != host or parts.scheme not in ("http", "https"):
            continue
        path = parts.path.lower()
        if any(hint in path for hint in _PAGE_HINTS):
            clean = f"{parts.scheme}://{parts.netloc}{parts.path}"
            if clean not in chosen and clean.rstrip("/") != home.url.rstrip("/"):
                chosen.append(clean)
        if len(chosen) >= _MAX_EXTRA_PAGES:
            break
    return chosen


_SYSTEM = (
    "You extract a factual business profile from website text. Use ONLY the text provided. "
    "If something is not stated, use null or an empty list; never guess. Reply with one JSON object: "
    '{"company_name": str|null, "description": str|null, "industry": str|null, "products": [str], '
    '"services": [str], "target_markets": [str], "value_proposition": str|null, "differentiators": [str], '
    '"country": str|null, "findings": [{"category": "offering|audience|value_proposition|differentiator|market|other", '
    '"statement": str, "evidence": "an exact short quote copied from the text", "source_url": str}]}. '
    "Every finding needs an exact quote as evidence."
)


def _evidence_supported(evidence: str | None, corpus: str) -> bool:
    if not evidence:
        return False
    needle = re.sub(r"\s+", " ", evidence).strip().lower()
    return len(needle) >= 12 and needle in corpus


def run_website_research(db: Session, run_id: uuid.UUID) -> None:
    """Execute a queued website research run. Safe to call again: only a QUEUED run is executed."""
    run = db.get(ResearchRun, run_id)
    if run is None or run.status != RunStatus.QUEUED:
        return
    profile_id = run.input.get("business_profile_id")
    profile = db.get(BusinessProfile, uuid.UUID(profile_id)) if profile_id else None
    if profile is None or profile.workspace_id != run.workspace_id:
        run.status, run.error, run.completed_at = RunStatus.FAILED, "Business profile not found", _now()
        db.commit()
        return

    run.status, run.started_at = RunStatus.RUNNING, _now()
    db.commit()

    try:
        _execute(db, run, profile)
    except AppError as exc:
        db.rollback()
        run = db.get(ResearchRun, run_id)
        run.status, run.error, run.completed_at = RunStatus.FAILED, exc.message, _now()
        db.commit()
    except Exception:  # unexpected: keep details in logs, show a generic message
        db.rollback()
        run = db.get(ResearchRun, run_id)
        run.status, run.error, run.completed_at = RunStatus.FAILED, "Analysis failed unexpectedly", _now()
        db.commit()
        raise


def _execute(db: Session, run: ResearchRun, profile: BusinessProfile) -> None:
    home_raw = fetch_page(profile.website_url or "")
    pages = [parse_page(home_raw.final_url, home_raw.text)]
    for extra in _pick_extra_pages(pages[0]):
        try:
            fetched = fetch_page(extra)
            pages.append(parse_page(fetched.final_url, fetched.text))
        except AppError:
            continue  # a secondary page failing must not fail the whole analysis

    sources: dict[str, ResearchSource] = {}
    for page in pages:
        digest = hashlib.sha256(page.text.encode("utf-8")).hexdigest()
        source = ResearchSource(
            account_id=run.account_id,
            workspace_id=run.workspace_id,
            research_run_id=run.id,
            url=page.url,
            title=page.title,
            publisher=urlsplit(page.url).hostname,
            source_type="website",
            retrieved_at=_now(),
            content_hash=digest,
            excerpt=page.text[:1000],
            confidence=0.9,
        )
        db.add(source)
        sources[page.url] = source
    db.flush()

    corpus = " ".join(f"{p.title or ''} {p.description or ''} {' '.join(p.headings)} {p.text}" for p in pages)
    corpus_lower = re.sub(r"\s+", " ", corpus).lower()
    home = pages[0]

    extracted: dict | None = None
    summary: str
    if ai_configured():
        prompt = "\n\n".join(
            f"URL: {p.url}\nTitle: {p.title}\nDescription: {p.description}\nHeadings: {' | '.join(p.headings[:15])}\nText: {p.text}"
            for p in pages
        )
        result = structured_completion(_SYSTEM, prompt, profile="research", max_tokens=2500)
        record_ai_usage(db, account_id=run.account_id, workspace_id=run.workspace_id, result=result,
                        agent_run_id=run.agent_run_id, purpose="website_analysis")
        extracted = result.data
        summary = f"Analysed {len(pages)} page(s) of {urlsplit(home.url).hostname}."
    else:
        summary = (
            f"Read {len(pages)} page(s) of {urlsplit(home.url).hostname}. AI analysis is not configured, "
            "so only the page title and description were captured. Nothing has been inferred."
        )

    _apply_profile(db, run, profile, home, extracted, sources, corpus_lower)
    run.status, run.summary, run.completed_at = RunStatus.SUCCEEDED, summary, _now()
    db.commit()


def _clean_list(value: object, limit: int = 12) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:300] for v in value if isinstance(v, (str, int, float)) and str(v).strip()][:limit]


def _apply_profile(
    db: Session,
    run: ResearchRun,
    profile: BusinessProfile,
    home: ParsedPage,
    extracted: dict | None,
    sources: dict[str, ResearchSource],
    corpus_lower: str,
) -> None:
    home_source = sources[home.url]
    # Never overwrite something the user already confirmed or typed in.
    user_owned = profile.status == BusinessProfileStatus.CONFIRMED

    if extracted is None:
        if not user_owned:
            profile.description = profile.description or home.description
            profile.confidence = 0.2
            profile.status = BusinessProfileStatus.EXTRACTED
        if home.description:
            db.add(ResearchFinding(account_id=run.account_id, workspace_id=run.workspace_id, research_run_id=run.id,
                                   category="other", statement=home.description, evidence=home.description,
                                   source_id=home_source.id, confidence=0.6, is_inference=False))
        profile.extracted_data = {"mode": "metadata_only", "title": home.title, "site_name": home.site_name}
        return

    supported = 0
    total = 0
    for item in extracted.get("findings", [])[:25] if isinstance(extracted.get("findings"), list) else []:
        if not isinstance(item, dict) or not str(item.get("statement") or "").strip():
            continue
        total += 1
        evidence = str(item.get("evidence") or "").strip()
        ok = _evidence_supported(evidence, corpus_lower)
        supported += ok
        category = item.get("category") if item.get("category") in _FINDING_CATEGORIES else "other"
        source = sources.get(str(item.get("source_url") or "")) or home_source
        db.add(ResearchFinding(
            account_id=run.account_id, workspace_id=run.workspace_id, research_run_id=run.id,
            category=category, statement=str(item["statement"]).strip()[:1000],
            evidence=evidence[:1000] if ok else None,
            source_id=source.id if ok else None,
            confidence=0.85 if ok else 0.3,
            is_inference=not ok,  # a statement without a verifiable quote is shown as an inference
        ))

    if not user_owned:
        def pick(key: str, limit: int = 4000) -> str | None:
            value = extracted.get(key)
            return str(value).strip()[:limit] if isinstance(value, str) and value.strip() else None

        profile.description = pick("description") or profile.description or home.description
        profile.industry = pick("industry", 160) or profile.industry
        profile.value_proposition = pick("value_proposition") or profile.value_proposition
        profile.country = pick("country", 120) or profile.country
        profile.products = _clean_list(extracted.get("products")) or profile.products
        profile.services = _clean_list(extracted.get("services")) or profile.services
        profile.target_markets = _clean_list(extracted.get("target_markets")) or profile.target_markets
        profile.differentiators = _clean_list(extracted.get("differentiators")) or profile.differentiators
        profile.confidence = round(0.4 + 0.5 * (supported / total), 2) if total else 0.4
        profile.status = BusinessProfileStatus.EXTRACTED
    profile.extracted_data = {"mode": "ai", "findings_total": total, "findings_with_evidence": supported}

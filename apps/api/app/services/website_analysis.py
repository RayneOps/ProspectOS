from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.ai.structured import UNTRUSTED_RULE, ai_configured, record_ai_usage, structured_completion, untrusted
from app.core.errors import AppError
from app.models.enums import BusinessProfileStatus, RunStatus
from app.models.intelligence import BusinessProfile, ResearchFinding, ResearchRun, ResearchSource
from app.services.web_fetch import fetch_page, normalise_url

_PAGE_HINTS = ("about", "product", "solution", "service", "pricing", "customer", "platform", "company", "who-we")
_MAX_EXTRA_PAGES = 3
_MAX_TEXT_PER_PAGE = 6000
_FINDING_CATEGORIES = {"offering", "audience", "value_proposition", "differentiator", "market", "other"}
_SCALAR_FIELDS = {"description": 4000, "industry": 160, "value_proposition": 4000, "country": 120}
_LIST_FIELDS = ("products", "services", "target_markets", "differentiators")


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


def parse_page(url: str, html: str, max_chars: int = _MAX_TEXT_PER_PAGE) -> ParsedPage:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "template"]):
        tag.decompose()

    def meta(**attrs: str) -> str | None:
        node = soup.find("meta", attrs=attrs)
        value = node.get("content") if node else None
        return value.strip() if isinstance(value, str) and value.strip() else None

    title = soup.title.get_text(" ", strip=True) if soup.title else None
    headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"])][:30]
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:max_chars]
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
    '"country": str|null, "field_evidence": {"industry": str|null, "value_proposition": str|null, "country": str|null}, '
    '"findings": [{"category": "offering|audience|value_proposition|differentiator|market|other", '
    '"statement": str, "evidence": "an exact short quote copied from the text", "source_url": str}]}. '
    "Every finding needs an exact quote as evidence. field_evidence holds an exact short quote supporting that field, "
    "or null. Use the site's own wording for products, services, markets and differentiators."
) + UNTRUSTED_RULE


def _loose(text: str) -> str:
    """Words only: lower case, accents folded, punctuation and symbols (curly quotes, dashes, trademark signs) ignored."""
    import unicodedata

    folded = unicodedata.normalize("NFKD", re.sub("[\u2122\u00ae\u00a9]", " ", text)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", folded.lower()).strip()


def _evidence_supported(evidence: str | None, corpus: str) -> bool:
    """A quote counts when its words appear, in order and unchanged, in the page text."""
    if not evidence:
        return False
    needle = _loose(evidence)
    return len(needle) >= 12 and f" {needle} " in f" {_loose(corpus)} "


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_supports(value: str, quote: str | None) -> bool:
    """Whether a quote actually says the value: the whole value, or at least half of its significant words, appears in it.

    A quote that merely exists on the page proves nothing about a country or an industry it does not mention.
    """
    q, v = _squash(quote or ""), _squash(value or "")
    if not q or not v:
        return False
    if v in q:
        return True
    words = [w for w in re.findall(r"[a-z0-9]+", v) if len(w) >= 3 and w not in {"and", "the", "for", "inc", "ltd", "llc"}]
    if not words:
        return False
    present = sum(1 for w in words if re.search(rf"(?<!\w){re.escape(w)}", q))
    return present * 2 >= len(words)


def _appears(value: str, corpus: str) -> bool:
    """Whether the value occurs in the page text as whole words."""
    needle = _squash(value)
    return bool(needle) and re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", corpus) is not None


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
    by_digest: dict[str, ResearchSource] = {}
    unique_pages: list[ParsedPage] = []
    for page in pages:
        digest = hashlib.sha256(page.text.encode("utf-8")).hexdigest()
        # Single-page apps and redirects often serve identical text at several addresses: keep one copy.
        if digest in by_digest:
            continue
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
        sources[page.url] = by_digest[digest] = source
        unique_pages.append(page)
    db.flush()
    pages = unique_pages

    page_text = {
        p.url: _squash(f"{p.title or ''} {p.description or ''} {' '.join(p.headings)} {p.text}") for p in pages
    }
    home = pages[0]

    extracted: dict | None = None
    summary: str
    if ai_configured():
        prompt = "\n\n".join(
            f"URL: {p.url}\n" + untrusted(
                f"Title: {p.title}\nDescription: {p.description}\nHeadings: {' | '.join(p.headings[:15])}\nText: {p.text}"
            )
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

    # The user may have edited the profile while the pages and the model were being read.
    db.refresh(profile, with_for_update=True)
    _apply_profile(db, run, profile, home, extracted, sources, page_text)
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
    page_text: dict[str, str],
) -> None:
    """Record findings and fill the profile.

    A value goes into the profile only if the pages support it. Anything else, and any change to a field the
    user edited or to a confirmed profile, is kept as a suggestion for the user to accept or dismiss.
    """
    home_source = sources[home.url]
    previous = profile.extracted_data or {}
    confirmed = profile.status == BusinessProfileStatus.CONFIRMED
    user_fields = set(previous.get("user_fields") or [])
    field_status: dict[str, str] = dict(previous.get("field_status") or {})
    field_quotes: dict[str, str] = dict(previous.get("field_quotes") or {})
    suggestions: dict[str, dict] = {}
    host = (urlsplit(home.url).hostname or "").removeprefix("www.")

    # A different website: values read from the old one no longer apply.
    if not confirmed and previous.get("host") and previous["host"] != host:
        for field in (*_SCALAR_FIELDS, *_LIST_FIELDS):
            if field not in user_fields:
                setattr(profile, field, [] if field in _LIST_FIELDS else None)
                field_status.pop(field, None)
                field_quotes.pop(field, None)

    def place(field: str, value: object, supported: bool, status: str, quote: str | None = None) -> None:
        current = getattr(profile, field)
        if value == current:
            return
        if confirmed or field in user_fields or not supported:
            suggestions[field] = {"value": value, "found_on_site": supported, "quote": quote}
            return
        setattr(profile, field, value)
        field_status[field] = status
        if quote:
            field_quotes[field] = quote
        else:
            field_quotes.pop(field, None)

    keep = {"host": host, "user_fields": sorted(user_fields), "field_status": field_status,
            "field_quotes": field_quotes, "suggestions": suggestions}

    if extracted is None:
        if home.description:
            if not profile.description:
                place("description", home.description[:4000], True, "found_on_site", home.description[:1000])
            db.add(ResearchFinding(account_id=run.account_id, workspace_id=run.workspace_id, research_run_id=run.id,
                                   category="other", statement=home.description, evidence=home.description,
                                   source_id=home_source.id, confidence=0.6, is_inference=False))
        if not confirmed:
            profile.confidence = 0.2
            profile.status = BusinessProfileStatus.EXTRACTED
        profile.extracted_data = {**keep, "mode": "metadata_only", "title": home.title, "site_name": home.site_name}
        return

    supported_count = 0
    total = 0
    raw_findings = extracted.get("findings")
    for item in raw_findings[:25] if isinstance(raw_findings, list) else []:
        if not isinstance(item, dict) or not str(item.get("statement") or "").strip():
            continue
        total += 1
        evidence = str(item.get("evidence") or "").strip()
        # Attribute the quote to the page that actually contains it, not the page the model named.
        named = str(item.get("source_url") or "")
        candidates = [named, *page_text] if named in page_text else list(page_text)
        found_on = next((url for url in candidates if _evidence_supported(evidence, page_text[url])), None)
        supported_count += found_on is not None
        category = item.get("category") if item.get("category") in _FINDING_CATEGORIES else "other"
        db.add(ResearchFinding(
            account_id=run.account_id, workspace_id=run.workspace_id, research_run_id=run.id,
            category=category, statement=str(item["statement"]).strip()[:1000],
            evidence=evidence[:1000] if found_on else None,
            source_id=sources[found_on].id if found_on else None,
            confidence=0.85 if found_on else 0.3,
            is_inference=found_on is None,  # a statement without a verifiable quote is shown as an inference
        ))

    corpus = " ".join(page_text.values())
    quotes = extracted.get("field_evidence") if isinstance(extracted.get("field_evidence"), dict) else {}
    for field, limit in _SCALAR_FIELDS.items():
        raw = extracted.get(field)
        if not isinstance(raw, str) or not raw.strip():
            continue
        value = raw.strip()[:limit]
        if field == "description":
            place(field, value, True, "ai_summary")  # a summary by nature, and labelled as one
            continue
        quote = str(quotes.get(field) or "").strip()[:1000]
        quote_ok = _evidence_supported(quote, corpus)
        place(field, value, quote_ok or _appears(value, corpus), "found_on_site", quote if quote_ok else None)

    for field in _LIST_FIELDS:
        items = _clean_list(extracted.get(field))
        found = [i for i in items if _appears(i, corpus)]
        missing = [i for i in items if i not in found]
        if confirmed or field in user_fields:
            if items and items != getattr(profile, field):
                suggestions[field] = {"value": items, "found_on_site": not missing, "quote": None}
            continue
        if found:
            place(field, found, True, "found_on_site")
        if missing:
            suggestions[field] = {"value": missing, "found_on_site": False, "quote": None}

    if not confirmed:
        profile.confidence = round(0.4 + 0.5 * (supported_count / total), 2) if total else 0.4
        profile.status = BusinessProfileStatus.EXTRACTED
    profile.extracted_data = {**keep, "mode": "ai", "findings_total": total, "findings_with_evidence": supported_count}

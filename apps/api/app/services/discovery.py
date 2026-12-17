"""Market and company discovery: candidates from CSV files, pasted websites and (when configured) web search.

Search finds candidate pages. A separate step fetches each page where robots.txt allows, an extractor structures what the
page says, and only values backed by an exact quote from the page are kept as facts. Everything else stays labelled.
"""
from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.structured import UNTRUSTED_RULE, ai_configured, record_ai_usage, structured_completion, untrusted
from app.core.config import settings
from app.core.deps import AuthContext
from app.core.errors import AppError, NotFoundError, ValidationAppError
from app.models.discovery import CompanyCandidate, SavedSearch
from app.models.enums import RunStatus
from app.models.intelligence import IcpDefinition, IcpVersion, ResearchRun
from app.models.prospecting import Company
from app.services.providers import normalise_domain
from app.services.search_providers import require_search_provider
from app.services.web_fetch import fetch_page
from app.services.website_analysis import _appears, _evidence_supported, _squash, parse_page, quote_supports

_FITS = {"strong", "partial", "weak", "unclear"}
_FIELDS = {"industry": 160, "country": 120, "city": 120, "employee_range": 80}
# Pages that are never a company's own site; skipped to save fetches and quota.
_NOT_COMPANY_SITES = {
    "linkedin.com", "facebook.com", "twitter.com", "x.com", "instagram.com", "youtube.com", "wikipedia.org",
    "crunchbase.com", "glassdoor.com", "indeed.com", "reddit.com", "medium.com", "github.com", "tiktok.com",
}
_CSV_ALIASES = {
    "name": {"name", "company", "company name", "company_name", "business", "organisation", "organization"},
    "website": {"website", "url", "domain", "site", "web", "website url", "website_url"},
    "country": {"country"}, "city": {"city", "town", "location"}, "industry": {"industry", "sector"},
    "employee_range": {"employees", "size", "employee_range", "employee count", "company size"},
    "description": {"description", "about", "notes"},
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: object, limit: int) -> str | None:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value or "")).strip()
    return text[:limit] or None


# ---- criteria and saved searches

def criteria_from_icp(icp: IcpDefinition, version: IcpVersion | None) -> dict:
    content = (version.content if version else {}) or {}
    industries = [str(x) for x in content.get("industries") or []][:5]
    regions = [str(x) for x in content.get("regions") or []][:5]
    query = " ".join(industries[:3]).strip()
    if query and regions:
        query += " companies in " + ", ".join(regions[:3])
    return {"query": query, "countries": regions, "industries": industries, "keywords": [],
            "exclusions": [str(x) for x in content.get("exclusions") or []][:10]}


def current_version(db: Session, icp: IcpDefinition) -> IcpVersion | None:
    return (db.query(IcpVersion).filter(IcpVersion.icp_id == icp.id, IcpVersion.version_number == icp.current_version_number).first())


def _own(db: Session, model, ctx: AuthContext):
    return db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


def get_search(db: Session, ctx: AuthContext, search_id: uuid.UUID) -> SavedSearch:
    row = _own(db, SavedSearch, ctx).filter(SavedSearch.id == search_id).first()
    if row is None:
        raise NotFoundError("Saved search not found")
    return row


def get_icp(db: Session, ctx: AuthContext, icp_id: uuid.UUID) -> IcpDefinition:
    row = _own(db, IcpDefinition, ctx).filter(IcpDefinition.id == icp_id).first()
    if row is None:
        raise NotFoundError("ICP not found")
    return row


def get_candidate(db: Session, ctx: AuthContext, candidate_id: uuid.UUID) -> CompanyCandidate:
    row = _own(db, CompanyCandidate, ctx).filter(CompanyCandidate.id == candidate_id).first()
    if row is None:
        raise NotFoundError("Candidate not found")
    return row


# ---- duplicates

def _known_domains(db: Session, account_id: uuid.UUID, workspace_id: uuid.UUID) -> tuple[set[str], set[str]]:
    cand = {d for (d,) in db.query(CompanyCandidate.domain_normalized).filter(
        CompanyCandidate.workspace_id == workspace_id, CompanyCandidate.account_id == account_id,
        CompanyCandidate.domain_normalized.isnot(None))}
    comp = {d for (d,) in db.query(Company.domain_normalized).filter(
        Company.workspace_id == workspace_id, Company.account_id == account_id, Company.domain_normalized.isnot(None))}
    return cand, comp


def _name_key(name: str, country: str | None) -> str:
    return f"{_squash(name)}|{_squash(country or '')}"


# ---- CSV import

def _map_headers(fieldnames: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for original in fieldnames:
        key = original.strip().lower()
        for target, names in _CSV_ALIASES.items():
            if key in names and target not in mapping.values():
                mapping[original] = target
    return mapping


def import_csv(db: Session, ctx: AuthContext, text: str, search_id: uuid.UUID | None) -> dict:
    if len(text.encode("utf-8")) > settings.discovery_csv_max_bytes:
        raise ValidationAppError("That file is too large. Split it into smaller files.", code="csv_too_large")
    text = text.lstrip("\ufeff")
    if search_id:
        get_search(db, ctx, search_id)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ValidationAppError("The file has no header row", code="csv_invalid")
    mapping = _map_headers(list(reader.fieldnames))
    if "name" not in mapping.values() and "website" not in mapping.values():
        raise ValidationAppError(
            "Could not find a company name or website column. Use headers such as name, website, country.", code="csv_invalid")

    if _own(db, CompanyCandidate, ctx).count() + len(text.splitlines()) > settings.discovery_max_candidates:
        raise ValidationAppError("This workspace is at its candidate limit. Remove or exclude some first.", code="candidate_limit")
    cand_domains, comp_domains = _known_domains(db, ctx.account.id, ctx.workspace.id)
    nameless = {_name_key(n, c) for n, c in db.query(CompanyCandidate.name, CompanyCandidate.country).filter(
        CompanyCandidate.workspace_id == ctx.workspace.id, CompanyCandidate.domain_normalized.is_(None))}
    created = duplicates = already = 0
    invalid: list[dict] = []
    now = _now()
    try:
        rows = list(enumerate(reader, start=2))
    except csv.Error as exc:
        raise ValidationAppError("The file could not be read as CSV", code="csv_invalid") from exc
    if len(rows) > settings.discovery_csv_max_rows:
        raise ValidationAppError(f"A file can hold at most {settings.discovery_csv_max_rows} rows.", code="csv_too_large")
    for number, raw in rows:
        row = {mapping[k]: v for k, v in raw.items() if k in mapping}
        name = _clean(row.get("name"), 240)
        site = _clean(row.get("website"), 2048)
        domain = normalise_domain(site) if site else None
        if site and not domain:
            invalid.append({"row": number, "reason": "The website is not a valid address"})
            continue
        if not name and not domain:
            invalid.append({"row": number, "reason": "Needs a company name or a website"})
            continue
        name = name or domain
        country = _clean(row.get("country"), 120)
        if domain and domain in comp_domains:
            already += 1
            continue
        key = _name_key(name, country)
        if (domain and domain in cand_domains) or (not domain and key in nameless):
            duplicates += 1
            continue
        item = CompanyCandidate(
            account_id=ctx.account.id, workspace_id=ctx.workspace.id, search_id=search_id, name=name,
            domain_normalized=domain, website_url=(f"https://{domain}" if domain else None),
            description=_clean(row.get("description"), 4000), country=country, city=_clean(row.get("city"), 120),
            industry=_clean(row.get("industry"), 160), employee_range=_clean(row.get("employee_range"), 80),
            source_provider="csv_import", source_url=None, verification_status="user_provided", confidence=None,
            evidence=[], unverified={}, fit_reasons=[], state="new", first_seen_at=now, last_seen_at=now,
            created_by_user_id=ctx.user.id,
        )
        try:
            with db.begin_nested():
                db.add(item)
        except IntegrityError:
            duplicates += 1
            continue
        if domain:
            cand_domains.add(domain)
        else:
            nameless.add(key)
        created += 1
    db.commit()
    return {"created": created, "duplicates": duplicates, "already_saved": already, "invalid": invalid[:50],
            "invalid_count": len(invalid)}


def csv_safe(value: object) -> str:
    """Stop spreadsheet programs from running a cell as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


# ---- reading websites

_SYSTEM = (
    "You read the text of one web page and say what company it belongs to. Use ONLY the text provided; if something is not "
    "stated, use null. Never guess. Reply with one JSON object: "
    '{"is_company": bool, "company_name": str|null, "description": str|null, "industry": str|null, "country": str|null, '
    '"city": str|null, "employee_range": str|null, "field_evidence": {"industry": str|null, "country": str|null, '
    '"city": str|null, "employee_range": str|null}, "fit": "strong|partial|weak|unclear"|null, '
    '"fit_reasons": [{"statement": str, "evidence": "an exact short quote copied from the text"}]}. '
    "is_company is false for directories, news, social networks, marketplaces or personal pages. field_evidence holds an "
    "exact short quote supporting each field, or null. fit says how well the company matches the target description if one "
    "is given, else null; every fit reason needs an exact quote."
) + UNTRUSTED_RULE


def _target_text(criteria: dict, icp_summary: str | None) -> str:
    parts = []
    if criteria.get("query"):
        parts.append(f"Search: {criteria['query']}")
    for label, key in (("Countries", "countries"), ("Industries", "industries"), ("Keywords", "keywords"), ("Exclude", "exclusions")):
        if criteria.get(key):
            parts.append(f"{label}: {', '.join(map(str, criteria[key]))}")
    if icp_summary:
        parts.append(f"Ideal customer: {icp_summary}")
    return "\n".join(parts)


def read_company_site(db: Session, run: ResearchRun, *, url: str, source_provider: str, source_url: str | None,
                      target: str) -> tuple[dict | None, str | None]:
    """Fetch one page and build the candidate fields. Returns (fields, problem_code)."""
    page = fetch_page(url)  # SSRF-checked, robots.txt-aware
    parsed = parse_page(page.final_url, page.text)
    corpus = _squash(" ".join([parsed.title or "", parsed.description or "", " ".join(parsed.headings), parsed.text]))
    domain = normalise_domain(page.final_url)
    fields: dict = {
        "name": None, "domain": domain, "website_url": page.final_url, "description": parsed.description,
        "country": None, "city": None, "industry": None, "employee_range": None, "evidence": [], "unverified": {},
        "fit": None, "fit_reasons": [], "verification_status": "unconfirmed", "confidence": 0.2,
        "source_provider": source_provider, "source_url": source_url or page.final_url,
    }
    fallback_name = _clean(parsed.site_name or (parsed.title or "").split("|")[0].split(" - ")[0], 240)
    if parsed.description:
        fields["evidence"].append({"field": "description", "value": parsed.description[:300],
                                   "quote": parsed.description[:300], "url": page.final_url})
    data: dict = {}
    if ai_configured():
        context = (f"Target description:\n{untrusted(target)}\n\n" if target else "") + (
            f"Page address: {page.final_url}\nPage text:\n" + untrusted(
                "\n".join(x for x in (parsed.title, parsed.description, " | ".join(parsed.headings[:20]), parsed.text) if x)))
        result = structured_completion(_SYSTEM, context, profile="fast", max_tokens=900)
        record_ai_usage(db, account_id=run.account_id, workspace_id=run.workspace_id, result=result, purpose="discovery")
        data = result.data if isinstance(result.data, dict) else {}
    if data and data.get("is_company") is False:
        return None, "not_a_company"
    name = _clean(data.get("company_name"), 240)
    if not (name and _appears(name, corpus)):
        name = fallback_name
    fields["name"] = name or domain
    if data:
        evidence = data.get("field_evidence") if isinstance(data.get("field_evidence"), dict) else {}
        for field, limit in _FIELDS.items():
            value = _clean(data.get(field), limit)
            if not value:
                continue
            quote = evidence.get(field)
            if isinstance(quote, str) and _evidence_supported(quote, corpus) and quote_supports(value, quote):
                fields[field] = value
                fields["evidence"].append({"field": field, "value": value, "quote": quote.strip()[:300], "url": page.final_url})
            else:
                fields["unverified"][field] = value  # the page does not clearly say this
        summary = _clean(data.get("description"), 1000)
        if summary and not fields["description"]:
            fields["unverified"]["description"] = summary
        reasons = []
        for item in data.get("fit_reasons") or []:
            if isinstance(item, dict) and _evidence_supported(item.get("evidence"), corpus) and item.get("statement"):
                reasons.append({"statement": str(item["statement"])[:300], "quote": str(item["evidence"]).strip()[:300],
                                "url": page.final_url})
        fit = data.get("fit") if data.get("fit") in _FITS else None
        if fit in ("strong", "partial") and not reasons:
            fit = "unclear"  # a match claim needs a quote from the page
        if target:
            fields["fit"], fields["fit_reasons"] = fit or "unclear", reasons[:5]
        if fields["name"] and _appears(fields["name"], corpus) and data.get("is_company") is True:
            fields["verification_status"] = "website_confirmed"
            fields["confidence"] = round(min(0.9, 0.4 + 0.1 * len([e for e in fields["evidence"] if e["field"] != "description"])), 2)
    return fields, None


def _store_candidate(db: Session, run: ResearchRun, fields: dict, search_id: uuid.UUID | None) -> CompanyCandidate | None:
    now = _now()
    item = CompanyCandidate(
        account_id=run.account_id, workspace_id=run.workspace_id, search_id=search_id, found_in_run_id=run.id,
        name=fields["name"] or fields["domain"] or "Unknown", domain_normalized=fields["domain"],
        website_url=fields["website_url"], description=fields["description"], country=fields["country"],
        city=fields["city"], industry=fields["industry"], employee_range=fields["employee_range"],
        source_provider=fields["source_provider"], source_url=fields["source_url"],
        verification_status=fields["verification_status"], confidence=fields["confidence"], evidence=fields["evidence"],
        unverified=fields["unverified"], fit=fields["fit"], fit_reasons=fields["fit_reasons"], state="new",
        first_seen_at=now, last_seen_at=now, created_by_user_id=run.created_by_user_id,
    )
    try:
        with db.begin_nested():
            db.add(item)
    except IntegrityError:
        return None
    return item


def run_discovery(db: Session, run: ResearchRun) -> None:
    """Worker entry. Input: {"urls": [...]} or {"search_id": ...}, plus optional "icp_id" and "search_id"."""
    options = run.input or {}
    account_id, workspace_id = run.account_id, run.workspace_id
    search_id = uuid.UUID(options["search_id"]) if options.get("search_id") else None
    search = db.get(SavedSearch, search_id) if search_id else None
    if search is not None and (search.account_id != account_id or search.workspace_id != workspace_id):
        raise NotFoundError("Saved search not found")
    criteria = dict(search.criteria or {}) if search else {}
    icp_summary = None
    icp_id = options.get("icp_id") or (str(search.icp_id) if search and search.icp_id else None)
    if icp_id:
        icp = db.get(IcpDefinition, uuid.UUID(icp_id))
        if icp is not None and icp.account_id == account_id and icp.workspace_id == workspace_id:
            version = current_version(db, icp)
            icp_summary = ((version.content or {}).get("summary") if version else None) or icp.name
            if not criteria:
                criteria = criteria_from_icp(icp, version)
    target = _target_text(criteria, icp_summary)

    report: dict = {"providers": [], "found": 0, "created": 0, "duplicates": 0, "already_saved": 0,
                    "blocked_by_robots": 0, "failed": 0, "not_a_company": 0, "failures": []}
    work: list[tuple[str, str, str | None]] = []  # (url, provider, source url)
    if options.get("urls"):
        report["providers"].append("website_public")
        work = [(u, "website_public", None) for u in options["urls"]]
    elif search is not None:
        provider = require_search_provider()
        report["providers"].append(provider.key)
        query = (criteria.get("query") or "").strip()
        if not query:
            raise ValidationAppError("This search has no query. Add criteria or link an ICP first.", code="search_empty")
        hits = provider.search(query, country=None, count=min(20, settings.discovery_max_pages_per_run * 2))
        seen: set[str] = set()
        for hit in hits:
            domain = normalise_domain(hit.url)
            if not domain or domain in seen or any(domain == d or domain.endswith("." + d) for d in _NOT_COMPANY_SITES):
                continue
            seen.add(domain)
            work.append((hit.url, provider.key, hit.url))
        report["found"] = len(hits)
    else:
        raise ValidationAppError("Nothing to search", code="search_empty")

    cand_domains, comp_domains = _known_domains(db, account_id, workspace_id)
    for url, provider_key, source_url in work[: settings.discovery_max_pages_per_run]:
        domain = normalise_domain(url)
        if domain in comp_domains:
            report["already_saved"] += 1
            continue
        if domain in cand_domains:
            report["duplicates"] += 1
            db.query(CompanyCandidate).filter(
                CompanyCandidate.workspace_id == workspace_id, CompanyCandidate.domain_normalized == domain
            ).update({"last_seen_at": _now()})
            continue
        try:
            fields, problem = read_company_site(db, run, url=url, source_provider=provider_key, source_url=source_url, target=target)
        except AppError as exc:
            key = "blocked_by_robots" if exc.code in ("robots_disallowed", "robots_unconfirmed") else "failed"
            report[key] += 1
            report["failures"].append({"url": url[:200], "code": exc.code})
            continue
        if problem == "not_a_company" or fields is None:
            report["not_a_company"] += 1
            continue
        item = _store_candidate(db, run, fields, search_id)
        if item is None:
            report["duplicates"] += 1
            continue
        if fields["domain"]:
            cand_domains.add(fields["domain"])
        report["created"] += 1
        db.commit()
    if search is not None:
        search.last_run_at, search.last_run_id, search.run_count = _now(), run.id, (search.run_count or 0) + 1
    run.input = {**options, "report": report}
    parts = [f"{report['created']} new candidate(s)"]
    for label, key in (("already known", "duplicates"), ("already saved", "already_saved"),
                       ("blocked by robots.txt", "blocked_by_robots"), ("could not be read", "failed"),
                       ("not a company site", "not_a_company")):
        if report[key]:
            parts.append(f"{report[key]} {label}")
    if len(work) > settings.discovery_max_pages_per_run:
        parts.append(f"{len(work) - settings.discovery_max_pages_per_run} left unread (per-run limit)")
    run.summary = ", ".join(parts) + ". Candidates are unverified until you review them."
    run.status, run.completed_at = RunStatus.SUCCEEDED, _now()
    db.commit()


# ---- accepting candidates

def save_candidate(db: Session, ctx: AuthContext, item: CompanyCandidate) -> Company:
    company = None
    if item.domain_normalized:
        company = _own(db, Company, ctx).filter(Company.domain_normalized == item.domain_normalized).first()
    if company is None:
        company = Company(
            account_id=ctx.account.id, workspace_id=ctx.workspace.id, name=item.name, domain_normalized=item.domain_normalized,
            website_url=item.website_url, industry=item.industry, employee_range=item.employee_range, country=item.country,
            city=item.city, description=item.description, source_provider=item.source_provider, source_url=item.source_url,
            data_freshness_at=item.last_seen_at,
            raw_data={"candidate_id": str(item.id), "verification_status": item.verification_status,
                      "confidence": item.confidence, "evidence": item.evidence},
        )
        db.add(company)
        db.flush()
    item.company_id, item.state = company.id, "saved"
    db.commit()
    return company

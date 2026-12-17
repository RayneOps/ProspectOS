"""Decision-maker discovery: find people at a company, keep where each fact came from, never guess.

Sources are the company's own public pages, the user's CSV files and (when configured) Hunter. Email addresses are
never guessed from name patterns. Role relevance is a separate lens from company fit and is worked out when read.
"""
from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.structured import UNTRUSTED_RULE, ai_configured, record_ai_usage, structured_completion, untrusted
from app.core.config import settings
from app.core.deps import AuthContext
from app.core.errors import AppError, ConflictError, NotFoundError, ValidationAppError
from app.models.enums import RunStatus, SuppressionReason
from app.models.intelligence import IcpDefinition, IcpVersion, ResearchRun
from app.models.outreach import Suppression
from app.models.prospecting import Company, Contact
from app.services import providers as prov
from app.services.providers import NormalizedContact, normalise_domain
from app.services.web_fetch import fetch_page
from app.services.website_analysis import _appears, _evidence_supported, _squash, parse_page

_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_EMAIL_IN_TEXT = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
STALE_AFTER = timedelta(days=180)
_PEOPLE_HINTS = ("team", "about", "leadership", "people", "management", "who-we-are", "our-story", "company", "contact", "staff")
_MAX_PEOPLE_PAGES = 4
_MAX_PEOPLE_PER_PAGE = 25
EMAIL_STATES = {"verified", "publicly_listed", "provider_unverified", "inferred", "unknown", "conflicting"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: object, limit: int) -> str | None:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value or "")).strip()
    return text[:limit] or None


def _own(db: Session, model, ctx: AuthContext):
    return db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


# ---- inference (always labelled as inferred) and role relevance

_SENIORITY = (
    ("owner", ("founder", "co-founder", "owner", "proprietor", "managing partner")),
    ("c_level", ("chief", "ceo", "cto", "cfo", "coo", "cmo", "cio", "cro", "chro", "president", "managing director")),
    ("vp", ("vice president", "vp ", "vp,", "svp", "evp")),
    ("head", ("head of", "head,")),
    ("director", ("director",)),
    ("manager", ("manager", "lead", "supervisor")),
)
_FUNCTIONS = (
    ("sales", ("sales", "business development", "revenue", "account executive", "commercial")),
    ("marketing", ("marketing", "brand", "growth", "communications", "content")),
    ("finance", ("finance", "financial", "accounting", "accounts", "treasury", "cfo")),
    ("operations", ("operations", "operating", "logistics", "supply chain", "coo", "procurement")),
    ("technology", ("technology", "engineering", "software", "it ", "cto", "cio", "data", "information")),
    ("people", ("human resources", "hr ", "people", "talent", "chro", "recruit")),
    ("product", ("product", "design")),
    ("customer", ("customer", "support", "success", "service")),
    ("legal", ("legal", "counsel", "compliance")),
    ("general", ("chief executive officer", "managing director", "president", "founder", "owner", "general manager")),
)
_SENIOR = {"owner", "c_level", "vp", "head", "director"}


_ABBREVIATIONS = (
    (r"\bceo\b", "chief executive officer"), (r"\bcto\b", "chief technology officer"),
    (r"\bcfo\b", "chief financial officer"), (r"\bcoo\b", "chief operating officer"),
    (r"\bcmo\b", "chief marketing officer"), (r"\bcio\b", "chief information officer"),
    (r"\bcro\b", "chief revenue officer"), (r"\bchro\b", "chief human resources officer"),
    (r"\bmd\b", "managing director"), (r"\bsvp\b|\bevp\b", "vice president"), (r"\bvp\b", "vice president"),
    (r"\bops\b", "operations"), (r"\bhr\b", "human resources"), (r"\bbiz dev\b", "business development"),
    (r"co-?founder", "founder"), (r"\s*&\s*|\s+and\s+", " "),
)


def canonical(title: str | None) -> str:
    """Lower-case a title with common abbreviations spelled out, so CEO and Chief Executive Officer compare equal."""
    t = (title or "").lower()
    for pattern, full in _ABBREVIATIONS:
        t = re.sub(pattern, full if full != " " else " ", t)
    return re.sub(r"\s+", " ", t).strip()


def infer_seniority(title: str | None) -> str | None:
    t = f" {canonical(title)} "
    for label, words in _SENIORITY:
        if any(w in t for w in words):
            return label
    return None


def infer_function(title: str | None) -> str | None:
    t = f" {canonical(title)} "
    for label, words in _FUNCTIONS:
        if any(w in t for w in words):
            return label
    return None


def role_relevance(title: str | None, targets: list[str]) -> tuple[str | None, str | None]:
    """How well a title matches the roles being sought. None when no target roles were given."""
    targets = [t.strip() for t in targets if t and t.strip()]
    if not targets:
        return None, None
    if not title:
        return "unclear", "No title is known for this person."
    squashed = canonical(title)
    for target in targets:
        s = canonical(target)
        if s and (s in squashed or squashed in s):
            return "strong", f"The title matches the target role \u201c{target}\u201d."
    function, seniority = infer_function(title), infer_seniority(title)
    for target in targets:
        if function and function == infer_function(target):
            return "partial", f"Same function ({function}) as \u201c{target}\u201d, but a different title."
    if seniority in _SENIOR:
        return "weak", "A senior person, but not in the function you are targeting."
    return "weak", "The title does not match the target roles."


def effective_email_state(contact: Contact) -> str:
    if contact.email and contact.email_state not in ("conflicting",) and contact.data_freshness_at:
        if _now() - contact.data_freshness_at > STALE_AFTER:
            return "outdated"
    return contact.email_state or "unknown"


# ---- storing people

def _suppressed(db: Session, account_id: uuid.UUID, email: str | None) -> bool:
    return bool(email) and db.query(Suppression).filter(
        Suppression.account_id == account_id, Suppression.email_normalized == email).first() is not None


def _provenance(item: NormalizedContact, quote: str | None = None, inferred: bool = False) -> dict:
    return {"source": item.source_provider, "url": item.source_url, "quote": (quote or "")[:300] or None,
            "retrieved_at": _now().isoformat(), "inferred": inferred}


def _name_key(name: str) -> str:
    return _squash(re.sub(r"\([^)]*\)", "", name))


def upsert_contact(db: Session, *, account_id: uuid.UUID, workspace_id: uuid.UUID, company: Company,
                   item: NormalizedContact) -> tuple[Contact | None, str]:
    """Add a person, or add what is new to an existing record. A disagreement is recorded, never overwritten.

    Returns (contact, outcome) where outcome is created | existing | conflict | suppressed.
    """
    email = item.email.strip().lower() if item.email else None
    if _suppressed(db, account_id, email):
        return None, "suppressed"
    base = db.query(Contact).filter(Contact.account_id == account_id, Contact.workspace_id == workspace_id)
    match = base.filter(Contact.email_normalized == email).first() if email else None
    if match is None:
        key = _name_key(item.full_name)
        if key:
            match = next((c for c in base.filter(Contact.company_id == company.id).all() if _name_key(c.full_name) == key), None)
    now = _now()
    seniority = item.seniority or infer_seniority(item.title)
    function = item.department or infer_function(item.title)
    if match is None:
        provenance = {"name": _provenance(item, item.title_quote)}
        if item.title:
            provenance["title"] = _provenance(item, item.title_quote)
        if email:
            provenance["email"] = _provenance(item)
        if item.seniority is None and seniority:
            provenance["seniority"] = {**_provenance(item), "inferred": True}
        if item.department is None and function:
            provenance["function"] = {**_provenance(item), "inferred": True}
        contact = Contact(
            account_id=account_id, workspace_id=workspace_id, company_id=company.id, full_name=item.full_name[:240],
            first_name=item.first_name, last_name=item.last_name, title=item.title, seniority=seniority, department=function,
            email=email, email_normalized=email, linkedin_url=item.linkedin_url, phone=item.phone,
            source_provider=item.source_provider, source_url=item.source_url, data_freshness_at=now, raw_data=item.raw,
            email_state=item.email_state if email else "unknown", field_provenance=provenance,
            association=list(item.association), conflicts=[],
        )
        try:
            with db.begin_nested():
                db.add(contact)
        except IntegrityError:
            return None, "existing"
        return contact, "created"

    outcome = "existing"
    conflicts = list(match.conflicts or [])
    provenance = dict(match.field_provenance or {})

    def disagree(field: str, existing: str | None, incoming: str | None) -> None:
        nonlocal outcome
        entry = {"field": field, "existing": existing, "incoming": incoming, "source": item.source_provider,
                 "url": item.source_url, "incoming_state": item.email_state if field == "email" else None,
                 "seen_at": now.isoformat()}
        if not any(c["field"] == field and c["incoming"] == incoming for c in conflicts):
            conflicts.append(entry)
            outcome = "conflict"

    if item.title:
        if not match.title:
            match.title, provenance["title"] = item.title, _provenance(item, item.title_quote)
            match.seniority = match.seniority or seniority
            match.department = match.department or function
            outcome = "enriched"
        elif _squash(match.title) != _squash(item.title):
            disagree("title", match.title, item.title)
    if email:
        if not match.email:
            match.email, match.email_normalized, match.email_state = email, email, item.email_state
            provenance["email"] = _provenance(item)
            outcome = "enriched"
        elif match.email_normalized != email:
            disagree("email", match.email, email)
    if item.association and not match.association:
        match.association = list(item.association)
    if conflicts and any(c["field"] == "email" for c in conflicts):
        match.email_state = "conflicting"
    match.conflicts, match.field_provenance = conflicts, provenance
    match.data_freshness_at = now
    return match, outcome


def upsert_many(db: Session, *, account_id: uuid.UUID, workspace_id: uuid.UUID, company: Company,
                items: list[NormalizedContact]) -> dict:
    counts = {"created": 0, "existing": 0, "conflict": 0, "enriched": 0, "suppressed": 0}
    for item in items:
        _, outcome = upsert_contact(db, account_id=account_id, workspace_id=workspace_id, company=company, item=item)
        counts[outcome] = counts.get(outcome, 0) + 1
    db.flush()
    return counts


# ---- finding people on the company's own website

_SYSTEM = (
    "You read the text of one page from a company's own website and list the people it names who work at the company. "
    "Use ONLY the text provided; never guess. Reply with one JSON object: "
    '{"people": [{"name": str, "title": str|null, "quote": "an exact short quote copied from the text that names the '
    'person and, if given, their role"}]}. '
    "Skip customers, testimonials from other companies, authors of quotes, and anyone whose employer is not this company. "
    "Do not put email addresses or phone numbers in name or title; if the page prints an address right beside the person, "
    "leave it inside the quote."
) + UNTRUSTED_RULE


def _people_pages(home_url: str, links: list[str]) -> list[str]:
    from urllib.parse import urlsplit

    host = urlsplit(home_url).hostname
    chosen: list[str] = []
    for link in links:
        parts = urlsplit(link)
        if parts.hostname != host or parts.scheme not in ("http", "https"):
            continue
        if any(h in parts.path.lower() for h in _PEOPLE_HINTS):
            clean = f"{parts.scheme}://{parts.netloc}{parts.path}"
            if clean not in chosen and clean.rstrip("/") != home_url.rstrip("/"):
                chosen.append(clean)
        if len(chosen) >= _MAX_PEOPLE_PAGES - 1:
            break
    return chosen


def find_people_on_website(db: Session, run: ResearchRun, company: Company) -> tuple[list[NormalizedContact], dict]:
    report = {"pages_read": 0, "pages_blocked": 0, "pages_failed": 0, "rejected": 0}
    if not company.domain_normalized:
        raise ValidationAppError("This company has no website to read", code="no_domain")
    if not ai_configured():
        raise AppError("AI is not set up, so people cannot be picked out of web pages. You can import a CSV instead.",
                       code="provider_not_configured", status_code=409)
    home = fetch_page(f"https://{company.domain_normalized}")
    pages = [(home, parse_page(home.final_url, home.text, max_chars=9000))]
    report["pages_read"] += 1
    for url in _people_pages(home.final_url, pages[0][1].links):
        try:
            fetched = fetch_page(url)
        except AppError as exc:
            report["pages_blocked" if exc.code in ("robots_disallowed", "robots_unconfirmed") else "pages_failed"] += 1
            continue
        pages.append((fetched, parse_page(fetched.final_url, fetched.text, max_chars=9000)))
        report["pages_read"] += 1

    people: list[NormalizedContact] = []
    seen: set[str] = set()
    for fetched, parsed in pages:
        corpus = _squash(" ".join([parsed.title or "", " ".join(parsed.headings), parsed.text]))
        text = "\n".join(x for x in (parsed.title, " | ".join(parsed.headings[:30]), parsed.text) if x)
        result = structured_completion(_SYSTEM, f"Company: {company.name}\nPage: {fetched.final_url}\n" + untrusted(text),
                                       profile="fast", max_tokens=1500)
        record_ai_usage(db, account_id=run.account_id, workspace_id=run.workspace_id, result=result, purpose="people_discovery")
        entries = result.data.get("people") if isinstance(result.data, dict) else None
        for entry in (entries if isinstance(entries, list) else [])[:_MAX_PEOPLE_PER_PAGE]:
            if not isinstance(entry, dict):
                continue
            name, quote = _clean(entry.get("name"), 240), entry.get("quote")
            # A person counts only if the quote is on the page and the name is in the quote.
            if not name or not isinstance(quote, str) or not _evidence_supported(quote, corpus) or not _appears(name, _squash(quote)):
                report["rejected"] += 1
                continue
            key = _name_key(name)
            if key in seen:
                continue
            seen.add(key)
            title = _clean(entry.get("title"), 240)
            if title and not _appears(title, _squash(quote)):
                title = None  # the quote does not support this title
            first, _, last = name.partition(" ")
            # An address printed in the same quote as the name belongs to that person as far as the page says.
            quoted = _EMAIL_IN_TEXT.search(quote)
            people.append(NormalizedContact(
                full_name=name, title=title, first_name=first or None, last_name=last or None,
                email=quoted.group(0).lower() if quoted else None,
                source_provider="website_public", source_url=fetched.final_url,
                email_state="publicly_listed" if quoted else "unknown",
                title_quote=quote.strip()[:300],
                association=[{"quote": quote.strip()[:300], "url": fetched.final_url, "retrieved_at": _now().isoformat()}],
            ))
    return people, report


def run_contact_discovery(db: Session, run: ResearchRun) -> None:
    options = run.input or {}
    company = db.get(Company, uuid.UUID(options["company_id"])) if options.get("company_id") else None
    if company is None or company.account_id != run.account_id or company.workspace_id != run.workspace_id:
        raise NotFoundError("Company not found")
    people, report = find_people_on_website(db, run, company)
    counts = upsert_many(db, account_id=run.account_id, workspace_id=run.workspace_id, company=company, items=people)
    company.data_freshness_at = _now()
    run.input = {**options, "report": {**report, **counts}}
    parts = [f"{counts['created']} new {'person' if counts['created'] == 1 else 'people'}"]
    for label, key in (("already known", "existing"), ("added details to existing records", "enriched"),
                       ("with conflicting details to review", "conflict"), ("on your do-not-contact list", "suppressed"),
                       ("pages blocked by robots.txt", "pages_blocked"), ("pages could not be read", "pages_failed"),
                       ("not supported by a quote and left out", "rejected")):
        value = counts.get(key, report.get(key, 0))
        if value:
            parts.append(f"{value} {label}")
    if not people:
        parts.append("no named people were found on the pages read")
    run.summary = f"Read {report['pages_read']} page(s) of {company.domain_normalized}: " + ", ".join(parts) + "."
    run.status, run.completed_at = RunStatus.SUCCEEDED, _now()
    db.commit()


# ---- CSV import with a mapping the user confirms

_FIELDS = {
    "full_name": {"name", "full name", "full_name", "contact", "person", "contact name"},
    "first_name": {"first name", "first_name", "firstname", "given name"},
    "last_name": {"last name", "last_name", "lastname", "surname", "family name"},
    "title": {"title", "job title", "job_title", "role", "position"},
    "email": {"email", "e-mail", "email address", "work email", "email_address"},
    "linkedin_url": {"linkedin", "linkedin url", "linkedin_url", "profile"},
    "company": {"company", "company name", "organisation", "organization", "employer"},
    "website": {"website", "domain", "company website", "url"},
}
IMPORT_FIELDS = list(_FIELDS)


def _read_csv(text: str):
    if len(text.encode("utf-8")) > settings.discovery_csv_max_bytes:
        raise ValidationAppError("That file is too large. Split it into smaller files.", code="csv_too_large")
    text = text.lstrip("\ufeff")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ValidationAppError("The file has no header row", code="csv_invalid")
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise ValidationAppError("The file could not be read as CSV", code="csv_invalid") from exc
    if len(rows) > settings.discovery_csv_max_rows:
        raise ValidationAppError(f"A file can hold at most {settings.discovery_csv_max_rows} rows.", code="csv_too_large")
    return [h for h in reader.fieldnames if h], rows


def csv_preview(text: str) -> dict:
    headers, rows = _read_csv(text)
    suggested: dict[str, str] = {}
    for header in headers:
        for field, names in _FIELDS.items():
            if header.strip().lower() in names and field not in suggested:
                suggested[field] = header
    return {"headers": headers, "suggested_mapping": suggested, "row_count": len(rows),
            "sample": [{h: (r.get(h) or "")[:120] for h in headers} for r in rows[:5]], "fields": IMPORT_FIELDS}


def _find_company(db: Session, ctx: AuthContext, name: str | None, site: str | None) -> Company | None:
    domain = normalise_domain(site) if site else None
    query = _own(db, Company, ctx)
    if domain:
        found = query.filter(Company.domain_normalized == domain).first()
        if found:
            return found
    if name:
        for c in query.filter(Company.name.ilike(name.strip())).limit(2).all():
            return c
    return None


def import_contacts_csv(db: Session, ctx: AuthContext, text: str, mapping: dict[str, str], company_id: uuid.UUID | None) -> dict:
    headers, rows = _read_csv(text)
    bad = [h for h in mapping.values() if h not in headers]
    if bad or any(k not in IMPORT_FIELDS for k in mapping):
        raise ValidationAppError("The column mapping does not match the file", code="csv_invalid")
    if "full_name" not in mapping and "first_name" not in mapping and "last_name" not in mapping:
        raise ValidationAppError("Map at least a name column", code="csv_invalid")
    fixed = None
    if company_id:
        fixed = _own(db, Company, ctx).filter(Company.id == company_id).first()
        if fixed is None:
            raise NotFoundError("Company not found")
    elif "company" not in mapping and "website" not in mapping:
        raise ValidationAppError("Choose a company, or map a company or website column", code="csv_invalid")
    counts = {"created": 0, "existing": 0, "conflict": 0, "enriched": 0, "suppressed": 0}
    problems: list[dict] = []
    for number, raw in enumerate(rows, start=2):
        row = {field: (raw.get(header) or "").strip() for field, header in mapping.items()}
        first, last = _clean(row.get("first_name"), 120), _clean(row.get("last_name"), 120)
        name = _clean(row.get("full_name"), 240) or _clean(" ".join(x for x in (first, last) if x), 240)
        if not name:
            problems.append({"row": number, "reason": "No name"})
            continue
        email = (row.get("email") or "").strip().lower() or None
        if email and not _EMAIL.match(email):
            problems.append({"row": number, "reason": "The email address is not valid"})
            continue
        company = fixed or _find_company(db, ctx, row.get("company"), row.get("website"))
        if company is None:
            problems.append({"row": number, "reason": "No matching company in your list. Add the company first."})
            continue
        item = NormalizedContact(
            full_name=name, first_name=first, last_name=last, email=email, title=_clean(row.get("title"), 240),
            linkedin_url=_clean(row.get("linkedin_url"), 2048), source_provider="csv_import", email_state="unknown",
            association=[{"quote": None, "url": None, "retrieved_at": _now().isoformat(), "note": "Stated in the file you imported"}],
        )
        _, outcome = upsert_contact(db, account_id=ctx.account.id, workspace_id=ctx.workspace.id, company=company, item=item)
        counts[outcome] = counts.get(outcome, 0) + 1
    db.commit()
    return {**counts, "problems": problems[:50], "problem_count": len(problems)}


# ---- conflicts, suppression, deletion

def get_contact(db: Session, ctx: AuthContext, contact_id: uuid.UUID) -> Contact:
    row = _own(db, Contact, ctx).filter(Contact.id == contact_id).first()
    if row is None:
        raise NotFoundError("Person not found")
    return row


def resolve_conflict(db: Session, ctx: AuthContext, contact: Contact, index: int, choice: str) -> Contact:
    conflicts = list(contact.conflicts or [])
    if not 0 <= index < len(conflicts):
        raise NotFoundError("Conflict not found")
    conflict = conflicts.pop(index)
    if choice == "incoming":
        provenance = dict(contact.field_provenance or {})
        provenance[conflict["field"]] = {"source": conflict["source"], "url": conflict.get("url"), "quote": None,
                                         "retrieved_at": conflict["seen_at"], "inferred": False, "chosen_by_user": True}
        if conflict["field"] == "title":
            contact.title = conflict["incoming"]
        elif conflict["field"] == "email":
            value = (conflict["incoming"] or "").lower()
            clash = _own(db, Contact, ctx).filter(Contact.email_normalized == value, Contact.id != contact.id).first()
            if clash:
                raise ConflictError("Another person already has that email address", code="contact_exists")
            contact.email = contact.email_normalized = value
            contact.email_state = conflict.get("incoming_state") or "unknown"
        contact.field_provenance = provenance
    contact.conflicts = conflicts
    if not any(c["field"] == "email" for c in conflicts) and contact.email_state == "conflicting":
        contact.email_state = "unknown"
    db.commit()
    return contact


def suppress(db: Session, ctx: AuthContext, contact: Contact, reason: str) -> None:
    try:
        why = SuppressionReason(reason)
    except ValueError as exc:
        raise ValidationAppError("Unknown reason", code="invalid_reason") from exc
    contact.suppressed_at, contact.suppression_reason = _now(), why.value
    if contact.email_normalized and not db.query(Suppression).filter(
            Suppression.account_id == ctx.account.id, Suppression.email_normalized == contact.email_normalized).first():
        db.add(Suppression(account_id=ctx.account.id, workspace_id=ctx.workspace.id,
                           email_normalized=contact.email_normalized, reason=why, source="people"))
    db.commit()


def delete_person(db: Session, ctx: AuthContext, contact: Contact, remember: bool) -> None:
    """Erase a person. By default the address is remembered as do-not-contact so a rediscovery does not bring it back."""
    if remember and contact.email_normalized and not db.query(Suppression).filter(
            Suppression.account_id == ctx.account.id, Suppression.email_normalized == contact.email_normalized).first():
        db.add(Suppression(account_id=ctx.account.id, workspace_id=ctx.workspace.id,
                           email_normalized=contact.email_normalized, reason=SuppressionReason.DELETION_REQUEST, source="people"))
    db.delete(contact)
    db.commit()


def targets_from_icp(db: Session, ctx: AuthContext, icp_id: uuid.UUID) -> list[str]:
    icp = _own(db, IcpDefinition, ctx).filter(IcpDefinition.id == icp_id).first()
    if icp is None:
        raise NotFoundError("ICP not found")
    version = db.query(IcpVersion).filter(IcpVersion.icp_id == icp.id, IcpVersion.version_number == icp.current_version_number).first()
    return [str(r) for r in ((version.content or {}).get("buyer_roles") or [])][:20] if version else []

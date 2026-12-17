"""Opportunity qualification: is this company worth pursuing, and how likely is it to buy?

The dimensions stay separate: company fit, contact fit, need evidence, buying signals, purchase likelihood and data
confidence. The AI is used only to read the company's own pages and quote what they say; every quote is checked against
the page text. The likelihood category is decided by a fixed, system-defined policy over that checked evidence (the
same for everyone in V1) and is never taken from the AI.
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from app.ai.structured import UNTRUSTED_RULE, ai_configured, record_ai_usage, structured_completion, untrusted
from app.core.deps import AuthContext
from app.core.errors import AppError, NotFoundError, ValidationAppError
from app.models.enums import IcpStatus, LeadStatus, RunStatus
from app.models.intelligence import BusinessProfile, BuyingSignal, IcpDefinition, IcpVersion, ResearchRun
from app.models.opportunity import OpportunityReport
from app.models.prospecting import Company, Contact, Lead
from app.services.knowledge import knowledge_block
from app.services.market import business_context
from app.services.people import effective_email_state, role_relevance
from app.services.web_fetch import fetch_page
from app.services.website_analysis import _evidence_supported, _squash, parse_page, quote_supports

POLICY_VERSION = "v1"
RECENT_DAYS = 365
STALE_RECORD_DAYS = 180
_PAGE_HINTS = ("career", "job", "news", "blog", "press", "about", "product", "solution", "customer", "tender", "procure", "expansion", "pricing")
_MAX_EXTRA_PAGES = 3
_SIGNAL_TYPES = {"hiring", "expansion", "funding", "procurement", "launch", "public_request", "leadership_change", "partnership", "other"}
_RANK = {"strong": 0, "partial": 1, "weak": 2, "unclear": 3}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---- geography (static reference, used only to compare a country with an ICP region)

_REGIONS = {
    "west africa": {"nigeria", "ghana", "senegal", "ivory coast", "cote d'ivoire", "benin", "togo", "mali", "burkina faso", "niger",
                    "guinea", "sierra leone", "liberia", "gambia", "cape verde", "mauritania"},
    "east africa": {"kenya", "rwanda", "uganda", "tanzania", "ethiopia", "burundi", "somalia", "south sudan", "djibouti", "eritrea"},
    "north africa": {"egypt", "morocco", "algeria", "tunisia", "libya", "sudan"},
    "southern africa": {"south africa", "namibia", "botswana", "zimbabwe", "zambia", "mozambique", "malawi", "lesotho", "eswatini", "angola"},
    "central africa": {"cameroon", "gabon", "congo", "democratic republic of the congo", "chad", "central african republic", "equatorial guinea"},
}
_AFRICA = set().union(*_REGIONS.values())
_REGIONS["africa"] = _AFRICA
_OTHER_COUNTRIES = {"united kingdom", "united states", "canada", "india", "germany", "france", "united arab emirates", "australia"}
_ALIASES = {"uk": "united kingdom", "great britain": "united kingdom", "england": "united kingdom", "usa": "united states",
            "us": "united states", "united states of america": "united states", "uae": "united arab emirates",
            "côte d'ivoire": "ivory coast", "cote d’ivoire": "ivory coast", "drc": "democratic republic of the congo"}


def _norm(value: str | None) -> str:
    v = re.sub(r"\s+", " ", (value or "").strip().lower())
    return _ALIASES.get(v, v)


def _word_in(needle: str, haystack: str | None) -> bool:
    n, h = _squash(needle), _squash(haystack or "")
    return bool(n) and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", h) is not None


_STOP = {"and", "the", "of", "for", "services", "service", "companies", "company", "industry", "sector", "solutions", "business", "businesses"}


def _tokens(text: str | None) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 4 and t not in _STOP}


def _share_word(a: str | None, b: str | None) -> bool:
    """Whether two phrases share a significant word, allowing simple stems (health / healthcare)."""
    return any(x == y or (min(len(x), len(y)) >= 5 and (x.startswith(y) or y.startswith(x))) for x in _tokens(a) for y in _tokens(b))


def _url_key(url: str) -> str:
    return url.strip().split("#")[0].rstrip("/").lower()


def _range(text: str | None) -> tuple[int, int] | None:
    """A headcount range from text like '10-50', '51 to 200 employees', '500+'. None when it cannot be read."""
    t = (text or "").lower().replace(",", "")
    m = re.search(r"(\d+)\s*(?:-|–|to)\s*(\d+)", t)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return (min(a, b), max(a, b))
    m = re.search(r"(\d+)\s*\+|(?:over|more than|above)\s*(\d+)|(\d+)\s*(?:and above|or more)", t)
    if m:
        n = int(next(g for g in m.groups() if g))
        return (n, 10**9)
    m = re.search(r"(?:under|fewer than|less than|up to)\s*(\d+)", t)
    if m:
        return (0, int(m.group(1)))
    return None


# ---- company fit

def _criteria(company: Company, content: dict, site_facts: dict | None = None) -> tuple[list[dict], list[str]]:
    """Compare the company with the ICP. A value the record lacks may come from a quote on the company's own site."""
    provenance = f"{company.source_provider.replace('_', ' ')}"
    status = (company.raw_data or {}).get("verification_status")
    if status:
        provenance += f" ({status.replace('_', ' ')})"
    facts = site_facts or {}
    rows: list[dict] = []
    industry_value, industry_src = company.industry, provenance
    if not industry_value and facts.get("industry"):
        industry_value, industry_src = facts["industry"]["value"], "company website, quoted"
    country_value, country_src = company.country, provenance
    if not country_value and facts.get("country"):
        country_value, country_src = facts["country"]["value"], "company website, quoted"
    size_text, size_src = company.employee_range, provenance
    if not company.employee_count and not company.employee_range and facts.get("employee_range"):
        size_text, size_src = facts["employee_range"]["value"], "company website, quoted"

    industries = [str(x) for x in content.get("industries") or []]
    if industries:
        value, result, note = industry_value, "unknown", "No industry is recorded for this company."
        if value:
            hit = next((i for i in industries if _share_word(i, value)), None)
            result, note = ("match", f"“{value}” overlaps with “{hit}”.") if hit else ("mismatch", f"“{value}” does not match any target industry.")
        elif company.description:
            hit = next((i for i in industries if _word_in(i, company.description)), None)
            if hit:
                result, note = "match", f"The description mentions “{hit}”."
        rows.append({"criterion": "industry", "icp": industries, "company_value": value, "status": result, "note": note, "source": industry_src})

    regions = [str(x) for x in content.get("regions") or []]
    if regions:
        country = _norm(country_value)
        result, note = "unknown", "No country is recorded for this company."
        if country:
            matched = next((r for r in regions if _norm(r) == country or country in _REGIONS.get(_norm(r), set())), None)
            label = country_value
            resolvable = all(_norm(r) in _REGIONS or _norm(r) in _AFRICA or _norm(r) in _OTHER_COUNTRIES for r in regions)
            if matched:
                result, note = "match", f"{label} is within “{matched}”."
            elif resolvable:
                result, note = "mismatch", f"{label} is outside the target regions."
            else:
                note = f"Cannot tell whether {label} is inside the target regions."
        rows.append({"criterion": "region", "icp": regions, "company_value": country_value, "status": result, "note": note, "source": country_src})

    sizes = [str(x) for x in content.get("company_sizes") or []]
    if sizes:
        actual = (company.employee_count, company.employee_count) if company.employee_count else _range(size_text)
        wanted = [r for r in (_range(s) for s in sizes) if r]
        result, note = "unknown", "No headcount is recorded for this company." if not actual else "The target size cannot be read as a number range."
        if actual and wanted:
            ok = any(actual[0] <= hi and actual[1] >= lo for lo, hi in wanted)
            result, note = ("match", "The headcount overlaps a target size.") if ok else ("mismatch", "The headcount is outside the target sizes.")
        rows.append({"criterion": "company size", "icp": sizes, "company_value": size_text or (str(company.employee_count) if company.employee_count else None),
                     "status": result, "note": note, "source": size_src})

    hits = [x for x in (str(e) for e in content.get("exclusions") or [])
            if any(_word_in(x, f) for f in (company.industry, industry_value, company.name, company.description))]
    return rows, hits


def company_fit(rows: list[dict], excluded: list[str]) -> str:
    if excluded:
        return "excluded"
    known = [r for r in rows if r["status"] != "unknown"]
    if not known:
        return "unclear"
    matches = sum(r["status"] == "match" for r in known)
    mismatches = len(known) - matches
    if mismatches == 0:
        return "strong" if len(known) >= 2 else "partial"
    return "partial" if matches > mismatches else "weak"


# ---- contact fit

def contact_fit(db: Session, company: Company, buyer_roles: list[str]) -> dict:
    people = db.query(Contact).filter(Contact.company_id == company.id, Contact.suppressed_at.is_(None)).all()
    if not buyer_roles:
        return {"label": "unclear", "best": None, "others": [], "gap": True, "note": "The ICP lists no buyer roles to compare against."}
    scored = []
    for c in people:
        label, reason = role_relevance(c.title, buyer_roles)
        scored.append((_RANK.get(label or "unclear", 3), 0 if (c.email and effective_email_state(c) != "conflicting") else 1, c, label, reason))
    scored.sort(key=lambda x: (x[0], x[1], x[2].full_name.lower()))

    def view(item) -> dict:
        _, _, c, label, reason = item
        return {"contact_id": str(c.id), "name": c.full_name, "title": c.title, "relevance": label, "reason": reason,
                "email": c.email, "email_state": effective_email_state(c), "linkedin_url": c.linkedin_url}

    if not scored:
        return {"label": "gap", "best": None, "others": [], "gap": True, "note": "No people are recorded for this company yet."}
    best = scored[0]
    label = best[3] or "unclear"
    gap = label not in ("strong", "partial")
    return {"label": label, "best": view(best), "others": [view(s) for s in scored[1:4]], "gap": gap,
            "note": "No one found has a title that matches the target roles." if gap else None}


# ---- reading the company's own pages

_SYSTEM = (
    "You read pages from one company's own website to help judge whether it is a good prospect for a seller. Use ONLY the "
    "page text. Never guess. Reply with one JSON object: "
    '{"need_evidence": [{"pain_point": str, "statement": str, "quote": "exact short quote", "url": str}], '
    '"buying_signals": [{"type": "hiring|expansion|funding|procurement|launch|public_request|leadership_change|partnership|other", '
    '"statement": str, "quote": "exact short quote", "url": str}], '
    '"company_facts": {"industry": {"value": str, "quote": str}|null, "country": {"value": str, "quote": str}|null, '
    '"employee_range": {"value": str, "quote": str}|null}, '
    '"hypotheses": [{"statement": str}], "offer_angle": str|null}. '
    "need_evidence: signs on the pages that the company has a problem the seller's offer could address, tied to one of the "
    "listed pain points. buying_signals: public signs about what the company itself is doing now (hiring for a relevant role, "
    "expanding, a tender or request for proposals, a launch, funding, new leadership). Descriptions of the company's product "
    "or features are NOT signals. company_facts: what the pages state about the company's industry, country and headcount, "
    "each with an exact quote; null if not stated. Every item needs an exact quote copied from the "
    "page named in url; if you cannot quote it, put it in hypotheses (a labelled guess, not evidence) or leave it out. "
    "Include any date that appears inside the quote. offer_angle is one or two sentences on how the seller's offer could "
    "address the evidence found; null if there is none."
) + UNTRUSTED_RULE

_MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                       "october", "november", "december"], start=1)}


def find_date(text: str) -> date | None:
    """A date written inside a quote (2026-03-14, 14 March 2026, March 14, 2026, March 2026). Future dates are ignored."""
    t = text.lower()
    found: date | None = None
    try:
        if m := re.search(r"\b(20\d{2}|19\d{2})-(\d{2})-(\d{2})\b", t):
            found = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        elif m := re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(_MONTHS) + r")\.?,?\s+(\d{4})\b", t):
            found = date(int(m.group(3)), _MONTHS[m.group(2)], int(m.group(1)))
        elif m := re.search(r"\b(" + "|".join(_MONTHS) + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", t):
            found = date(int(m.group(3)), _MONTHS[m.group(1)], int(m.group(2)))
        elif m := re.search(r"\b(" + "|".join(_MONTHS) + r")\.?\s+(\d{4})\b", t):
            found = date(int(m.group(2)), _MONTHS[m.group(1)], 1)
    except ValueError:
        return None
    return found if found and found <= _now().date() else None


def _extra_pages(home_url: str, links: list[str]) -> list[str]:
    host = urlsplit(home_url).hostname
    chosen: list[str] = []
    for link in links:
        parts = urlsplit(link)
        if parts.hostname != host or parts.scheme not in ("http", "https"):
            continue
        if any(h in parts.path.lower() for h in _PAGE_HINTS):
            clean = f"{parts.scheme}://{parts.netloc}{parts.path}"
            if clean not in chosen and clean.rstrip("/") != home_url.rstrip("/"):
                chosen.append(clean)
        if len(chosen) >= _MAX_EXTRA_PAGES:
            break
    return chosen


def gather_evidence(db: Session, run: ResearchRun, company: Company, content: dict, profile: BusinessProfile | None) -> dict:
    out = {"mode": "skipped", "pages": [], "need": [], "signals": [], "hypotheses": [], "offer_angle": None, "facts": {},
           "pages_blocked": 0, "pages_failed": 0, "rejected": 0, "rejected_reasons": {}, "note": None}
    if not company.domain_normalized:
        out["note"] = "This company has no website, so there is nothing to read."
        return out
    pages = []
    try:
        home = fetch_page(f"https://{company.domain_normalized}")
    except AppError as exc:
        out["pages_blocked" if exc.code in ("robots_disallowed", "robots_unconfirmed") else "pages_failed"] += 1
        out["note"] = ("The company's website does not allow automated reading (robots.txt)." if exc.code.startswith("robots")
                       else "The company's website could not be read.")
        return out
    parsed_home = parse_page(home.final_url, home.text, max_chars=5000)
    pages.append((home, parsed_home))
    for url in _extra_pages(home.final_url, parsed_home.links):
        try:
            fetched = fetch_page(url)
        except AppError as exc:
            out["pages_blocked" if exc.code in ("robots_disallowed", "robots_unconfirmed") else "pages_failed"] += 1
            continue
        pages.append((fetched, parse_page(fetched.final_url, fetched.text, max_chars=5000)))
    retrieved = _now().isoformat()
    corpora = {}
    actual_url = {}
    for fetched, parsed in pages:
        actual_url[_url_key(fetched.final_url)] = fetched.final_url
        corpora[_url_key(fetched.final_url)] = _squash(" ".join([parsed.title or "", parsed.description or "", " ".join(parsed.headings), parsed.text]))
        out["pages"].append({"url": fetched.final_url, "title": parsed.title, "retrieved_at": retrieved})
    if not ai_configured():
        out["note"] = "AI is not set up, so the pages were listed but not read for evidence."
        return out

    seller = business_context(profile) if profile else "The seller has not completed a business profile."
    pains = [str(p) for p in content.get("pain_points") or []][:10]
    triggers = [str(p) for p in content.get("buying_triggers") or []][:10]
    page_text = "\n\n".join(
        f"[PAGE {fetched.final_url}]\n" + "\n".join(x for x in (parsed.title, parsed.description, " | ".join(parsed.headings[:15]), parsed.text) if x)
        for fetched, parsed in pages)
    context = (f"Seller:\n{seller}\n\nPain points the seller addresses:\n" + "\n".join(f"- {p}" for p in pains)
               + ("\n\nBuying triggers to look for:\n" + "\n".join(f"- {t}" for t in triggers) if triggers else "")
               + knowledge_block(db, account_id=run.account_id, workspace_id=run.workspace_id)
               + f"\n\nCompany being assessed: {company.name}\n" + untrusted(page_text))
    result = structured_completion(_SYSTEM, context, profile="default", max_tokens=2500)
    record_ai_usage(db, account_id=run.account_id, workspace_id=run.workspace_id, result=result, purpose="opportunity_assessment")
    data = result.data if isinstance(result.data, dict) else {}
    out["mode"] = "ai"

    def reject(reason: str) -> None:
        out["rejected"] += 1
        out["rejected_reasons"][reason] = out["rejected_reasons"].get(reason, 0) + 1

    def checked(item) -> tuple[str, str, str] | None:
        if not isinstance(item, dict):
            reject("malformed")
            return None
        quote, url, statement = item.get("quote"), _url_key(str(item.get("url") or "")), str(item.get("statement") or "").strip()
        corpus = corpora.get(url)
        if not statement or not isinstance(quote, str):
            reject("no_quote")
            return None
        if corpus is None:
            reject("unknown_page")
            return None
        if not _evidence_supported(quote, corpus):
            reject("quote_not_on_page")
            return None
        return statement[:400], quote.strip()[:300], actual_url[url]

    for item in (data.get("need_evidence") or [])[:12]:
        if (c := checked(item)):
            out["need"].append({"pain_point": str(item.get("pain_point") or "")[:200] or None, "statement": c[0], "quote": c[1], "url": c[2]})
    seen: set[tuple[str, str]] = set()
    for item in (data.get("buying_signals") or [])[:12]:
        if (c := checked(item)) and (c[2], c[1]) not in seen:
            seen.add((c[2], c[1]))
            kind = item.get("type") if item.get("type") in _SIGNAL_TYPES else "other"
            when = find_date(c[1])  # only a date written in the quote counts
            out["signals"].append({"type": kind, "statement": c[0], "quote": c[1], "url": c[2], "date": when.isoformat() if when else None,
                                   "recent": bool(when and (_now().date() - when).days <= RECENT_DAYS), "origin": "company website"})
    corpus_all = " ".join(corpora.values())
    facts = data.get("company_facts") if isinstance(data.get("company_facts"), dict) else {}
    for key in ("industry", "country", "employee_range"):
        item = facts.get(key)
        if isinstance(item, dict) and item.get("value"):
            if not _evidence_supported(item.get("quote"), corpus_all):
                reject("quote_not_on_page")
            elif not quote_supports(str(item["value"]), item.get("quote")):
                reject("quote_does_not_say_it")
            else:
                out["facts"][key] = {"value": str(item["value"])[:160], "quote": str(item["quote"]).strip()[:300]}
    out["hypotheses"] = [str(h.get("statement"))[:300] for h in (data.get("hypotheses") or [])[:5] if isinstance(h, dict) and h.get("statement")]
    angle = data.get("offer_angle")
    out["offer_angle"] = str(angle).strip()[:500] if out["need"] and isinstance(angle, str) and angle.strip() else None
    return out


def user_signals(db: Session, company: Company) -> list[dict]:
    rows = db.query(BuyingSignal).filter(BuyingSignal.company_id == company.id, BuyingSignal.workspace_id == company.workspace_id).all()
    out = []
    for r in rows:
        meta = r.metadata_json or {}
        when = r.detected_at.date() if r.detected_at else None
        out.append({"type": r.signal_type, "statement": r.description, "quote": None, "url": meta.get("url"),
                    "date": when.isoformat() if when else None,
                    "recent": bool(when and (_now().date() - when).days <= RECENT_DAYS), "origin": "added by you",
                    "credible": bool(meta.get("url") and when), "signal_id": str(r.id)})
    return out


# ---- the policy (system-defined; the same for everyone in V1)

def likelihood(fit: str, need: list[dict], signals: list[dict], confidence: str) -> dict:
    credible = [s for s in signals if s.get("credible") or (s.get("quote") and s.get("date"))]
    recent = [s for s in credible if s.get("recent")]
    drivers: list[str] = []
    counters: list[str] = []
    if need:
        drivers.append(f"{len(need)} quoted sign(s) of a need the offer could address")
    if credible:
        drivers.append(f"{len(credible)} credible buying signal(s), {len(recent)} dated within the last year")
    if fit in ("strong", "partial"):
        drivers.append(f"company fit is {fit}")

    if fit == "excluded":
        counters.append("The company matches an exclusion in the ICP.")
        category = "low"
    elif fit == "unclear":
        counters.append("Too little is known about the company to compare it with the ICP.")
        category = "cannot_assess"
    elif fit == "weak":
        counters.append("The company matches few of the ICP criteria it can be checked against.")
        category = "low"
    elif fit == "strong" and need and len(credible) >= 2 and recent:
        category = "high"
    elif fit == "strong" and need:
        category = "moderate"
        counters.append("Timing and intent are not established: fewer than two credible signals, or none dated in the last year.")
    else:
        category = "possible"
        if not need:
            counters.append("No quoted evidence of a need was found.")
        if fit == "partial":
            counters.append("The fit is only partial.")
    if category in ("high", "moderate") and confidence == "low":
        category = "possible"
        counters.append("Data confidence is low, so the category is capped.")
    if fit not in ("excluded", "unclear", "weak") and not credible:
        counters.append("No credible buying signals were found; fit alone does not show intent to buy.")
    text = {
        "high": "Several credible, dated indicators support a near-term purchase, on top of a strong fit and a quoted need.",
        "moderate": "Strong fit and a quoted need, but active intent and timing are not established.",
        "possible": "The company plausibly fits, but there is not enough evidence to estimate the likelihood responsibly.",
        "low": "The fit, need or timing is weak, or something in the ICP rules the company out.",
        "cannot_assess": "The evidence is insufficient or conflicting, so no assessment is made.",
    }[category]
    return {"category": category, "explanation": text + " This is a reasoned recommendation, not a prediction that the company will buy.",
            "drivers": drivers, "counter_indicators": counters}


def data_confidence(rows: list[dict], company: Company, evidence: dict, contacts: dict) -> dict:
    reasons: list[str] = []
    known = sum(r["status"] != "unknown" for r in rows)
    completeness = known / len(rows) if rows else 0.0
    reasons.append(f"{known} of {len(rows)} ICP criteria could be checked against the company record")
    pages = len(evidence["pages"])
    reasons.append(f"{pages} page(s) of the company's own website were read" if pages else "No pages of the company's website could be read")
    if company.data_freshness_at and (_now() - company.data_freshness_at).days > STALE_RECORD_DAYS:
        reasons.append("The company record was last refreshed more than 180 days ago")
    conflicted = [p for p in [contacts.get("best")] + contacts.get("others", []) if p and p.get("email_state") == "conflicting"]
    if conflicted:
        reasons.append("Sources disagree about a contact's email address")
    if evidence["mode"] == "skipped":
        reasons.append("The pages were not read for evidence")
    if completeness < 0.34 or pages == 0:
        label = "low"
    elif completeness >= 0.67 and pages >= 2 and not conflicted and evidence["mode"] == "ai":
        label = "high"
    else:
        label = "medium"
    return {"label": label, "reasons": reasons}


def _action(category: str, contacts: dict, unknowns: list[str]) -> tuple[str, str]:
    best = contacts.get("best")
    if best and best.get("email") and best.get("email_state") not in ("conflicting",):
        channel = f"Email {best['name']} ({'verified' if best['email_state'] == 'verified' else 'address not independently verified'})"
    elif best and best.get("linkedin_url"):
        channel = f"LinkedIn message to {best['name']}"
    elif best:
        channel = f"{best['name']} has no contact route on record; find one before reaching out"
    else:
        channel = "No contact on record; find a decision-maker first"
    next_action = {
        "high": "Reach out soon, using the offer angle and citing the dated signals.",
        "moderate": "Reach out with an angle tied to the quoted need, and ask about timing.",
        "possible": "Research more before reaching out" + (f": {unknowns[0]}" if unknowns else "."),
        "low": "Do not pursue now unless the ICP or the company changes.",
        "cannot_assess": "Add what is missing (company details, website, contacts) and reassess.",
    }[category]
    return channel, next_action


def run_assessment(db: Session, run: ResearchRun) -> None:
    options = run.input or {}
    company = db.get(Company, uuid.UUID(options["company_id"])) if options.get("company_id") else None
    icp = db.get(IcpDefinition, uuid.UUID(options["icp_id"])) if options.get("icp_id") else None
    if company is None or company.account_id != run.account_id or company.workspace_id != run.workspace_id:
        raise NotFoundError("Company not found")
    if icp is None or icp.account_id != run.account_id or icp.workspace_id != run.workspace_id:
        raise NotFoundError("ICP not found")
    version = db.query(IcpVersion).filter(IcpVersion.icp_id == icp.id, IcpVersion.version_number == icp.current_version_number).first()
    content = (version.content if version else {}) or {}
    profile = (db.query(BusinessProfile).filter(BusinessProfile.account_id == run.account_id, BusinessProfile.workspace_id == run.workspace_id,
                                                BusinessProfile.is_primary.is_(True)).first())

    evidence = gather_evidence(db, run, company, content, profile)
    rows, excluded = _criteria(company, content, evidence["facts"])
    fit = company_fit(rows, excluded)
    contacts = contact_fit(db, company, [str(r) for r in content.get("buyer_roles") or []])
    signals = evidence["signals"] + user_signals(db, company)
    confidence = data_confidence(rows, company, evidence, contacts)
    verdict = likelihood(fit, evidence["need"], signals, confidence["label"])

    unknowns = [f"{r['criterion'].capitalize()}: {r['note']}" for r in rows if r["status"] == "unknown"]
    if contacts["gap"]:
        unknowns.append("Contact: " + (contacts["note"] or "no suitable decision-maker is known."))
    if not evidence["need"]:
        unknowns.append("Need: no quoted evidence of a problem the offer could address was found.")
    if not signals:
        unknowns.append("Timing: no buying signals were found.")
    elif not any(s.get("credible") or (s.get("quote") and s.get("date")) for s in signals):
        unknowns.append("Timing: the signals found carry no date, so they are listed but not counted.")
    if evidence["note"]:
        unknowns.append(evidence["note"])
    risks = [f"Matches the exclusion “{x}”." for x in excluded] + [f"{r['criterion'].capitalize()} mismatch: {r['note']}" for r in rows if r["status"] == "mismatch"]
    risks += verdict["counter_indicators"]
    channel, next_action = _action(verdict["category"], contacts, unknowns)
    now = _now()
    report = {
        "policy_version": POLICY_VERSION,
        "company": {"id": str(company.id), "name": company.name, "domain": company.domain_normalized, "country": company.country,
                    "industry": company.industry, "employee_range": company.employee_range, "description": company.description},
        "icp": {"id": str(icp.id), "name": icp.name, "version": icp.current_version_number, "status": icp.status.value},
        "company_fit": {"label": fit, "criteria": rows, "exclusions_hit": excluded},
        "contact_fit": contacts,
        "need_evidence": evidence["need"], "hypotheses": evidence["hypotheses"], "buying_signals": signals,
        "likelihood": verdict, "data_confidence": confidence, "sources": evidence["pages"],
        "unknowns": unknowns, "risks": risks, "offer_angle": evidence["offer_angle"],
        "recommended_channel": channel, "next_action": next_action,
        "evidence_gathering": {k: evidence[k] for k in ("mode", "pages_blocked", "pages_failed", "rejected", "rejected_reasons")},
        "site_facts": evidence["facts"],
        "last_researched_at": now.isoformat(),
    }
    best = contacts.get("best")
    row = OpportunityReport(
        account_id=run.account_id, workspace_id=run.workspace_id, company_id=company.id, icp_id=icp.id,
        icp_version_number=icp.current_version_number, contact_id=uuid.UUID(best["contact_id"]) if best else None, run_id=run.id,
        policy_version=POLICY_VERSION, company_fit=fit, contact_fit=contacts["label"], likelihood=verdict["category"],
        data_confidence=confidence["label"], report=report, decision="open", created_by_user_id=run.created_by_user_id, assessed_at=now)
    db.add(row)
    db.flush()
    run.input = {**options, "report_id": str(row.id)}
    run.summary = (f"{company.name}: company fit {fit}, purchase likelihood {verdict['category'].replace('_', ' ')}, "
                   f"data confidence {confidence['label']}.")
    run.status, run.completed_at = RunStatus.SUCCEEDED, now
    db.commit()


# ---- the user's decision

def _own(db: Session, ctx: AuthContext, model):
    return db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id)


def get_report(db: Session, ctx: AuthContext, report_id: uuid.UUID) -> OpportunityReport:
    row = _own(db, ctx, OpportunityReport).filter(OpportunityReport.id == report_id).first()
    if row is None:
        raise NotFoundError("Opportunity report not found")
    return row


def ensure_assessable(db: Session, ctx: AuthContext, company_id: uuid.UUID, icp_id: uuid.UUID) -> tuple[Company, IcpDefinition]:
    company = _own(db, ctx, Company).filter(Company.id == company_id).first()
    if company is None:
        raise NotFoundError("Company not found")
    icp = _own(db, ctx, IcpDefinition).filter(IcpDefinition.id == icp_id).first()
    if icp is None:
        raise NotFoundError("ICP not found")
    if icp.status != IcpStatus.ACTIVE:
        raise ValidationAppError("Mark the ICP as active (approved) before assessing companies against it.", code="icp_not_active")
    return company, icp


def decide(db: Session, ctx: AuthContext, row: OpportunityReport, decision: str, reason: str | None) -> dict:
    row.decision, row.decision_reason = decision, (reason or "").strip()[:1000] or None
    row.decided_by_user_id, row.decided_at = ctx.user.id, _now()
    lead_id = None
    if decision == "accepted" and row.contact_id:
        existing = _own(db, ctx, Lead).filter(Lead.contact_id == row.contact_id).first()
        if existing is None:
            lead = Lead(account_id=ctx.account.id, workspace_id=ctx.workspace.id, contact_id=row.contact_id, company_id=row.company_id,
                        icp_id=row.icp_id, status=LeadStatus.NEW, qualification_status="accepted",
                        qualification_reason=(row.decision_reason or f"Accepted from an opportunity report (likelihood: {row.likelihood.replace('_', ' ')})")[:500],
                        source_provider="opportunity_report", source_ref=str(row.id), owner_user_id=ctx.user.id)
            db.add(lead)
            db.flush()
            lead_id = str(lead.id)
        else:
            lead_id = str(existing.id)
    db.commit()
    item_id = None
    if decision == "accepted":
        from app.services.pipeline import from_report

        item = from_report(db, ctx, row)
        item_id = str(item.id) if item else None
    return {"lead_id": lead_id, "pipeline_item_id": item_id}


def add_signal(db: Session, ctx: AuthContext, company_id: uuid.UUID, kind: str, description: str, url: str | None, when: date | None) -> BuyingSignal:
    company = _own(db, ctx, Company).filter(Company.id == company_id).first()
    if company is None:
        raise NotFoundError("Company not found")
    if when and when > _now().date():
        raise ValidationAppError("The date cannot be in the future", code="invalid_date")
    row = BuyingSignal(account_id=ctx.account.id, workspace_id=ctx.workspace.id, company_id=company.id,
                       signal_type=kind if kind in _SIGNAL_TYPES else "other", description=description.strip()[:1000], strength=0,
                       detected_at=datetime(when.year, when.month, when.day, tzinfo=timezone.utc) if when else None,
                       metadata_json={"origin": "user", "url": (url or "").strip()[:2048] or None, "added_by": str(ctx.user.id)})
    db.add(row)
    db.commit()
    return row

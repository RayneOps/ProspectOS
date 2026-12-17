from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from app.core.config import settings
from app.core.errors import ProviderError, ProviderNotConfiguredError
from app.services.web_fetch import fetch_page
from app.services.website_analysis import parse_page

_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_GENERIC_LOCALS = {"info", "hello", "contact", "sales", "support", "admin", "office", "enquiries", "team", "hi"}


@dataclass
class NormalizedCompany:
    name: str
    domain: str | None = None
    website_url: str | None = None
    description: str | None = None
    country: str | None = None
    city: str | None = None
    linkedin_url: str | None = None
    source_provider: str = "manual"
    source_ref: str | None = None
    source_url: str | None = None
    raw: dict = field(default_factory=dict)


@dataclass
class NormalizedContact:
    full_name: str
    email: str | None = None
    title: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    seniority: str | None = None
    department: str | None = None
    linkedin_url: str | None = None
    phone: str | None = None
    source_provider: str = "manual"
    source_url: str | None = None
    email_state: str = "unknown"
    association: list = field(default_factory=list)
    title_quote: str | None = None
    raw: dict = field(default_factory=dict)


def normalise_domain(value: str) -> str | None:
    text = (value or "").strip().lower()
    if not text:
        return None
    if "://" not in text:
        text = "https://" + text
    host = (urlsplit(text).hostname or "").removeprefix("www.")
    return host if "." in host else None


def provider_status() -> list[dict]:
    """What discovery sources exist and whether each can be used right now."""
    return [
        {"key": "manual", "label": "Manual entry", "configured": True,
         "reason": None, "provides": ["companies", "contacts"]},
        {"key": "website_public", "label": "Company's public website", "configured": True, "reason": None,
         "provides": ["company details", "public contact addresses"],
         "limitation": "Only what the company publishes. Addresses are often generic (info@)."},
        {"key": "brave_search", "label": "Brave Search (web discovery)", "configured": bool(settings.brave_search_api_key),
         "reason": None if settings.brave_search_api_key else "Not activated: Brave needs a payment card even for its free credits",
         "provides": ["candidate company websites from a search query"],
         "limitation": "Search results are candidates only. Each page is read and checked before it counts."},
        {"key": "hunter", "label": "Hunter", "configured": bool(settings.hunter_api_key),
         "reason": None if settings.hunter_api_key else "HUNTER_API_KEY is not set", "provides": ["contacts by domain"],
         "limitation": "Uses paid credits. Check Hunter's terms before contacting people."},
        {"key": "companies_house", "label": "UK Companies House", "configured": bool(settings.companies_house_api_key),
         "reason": None if settings.companies_house_api_key else "COMPANIES_HOUSE_API_KEY is not set",
         "provides": ["UK company search"], "limitation": "UK registered companies only. No contacts."},
    ]


def website_public_discover(domain: str) -> tuple[NormalizedCompany, list[NormalizedContact]]:
    """Read a company's own public pages. Returns only what is on the page."""
    fetched = fetch_page(f"https://{domain}")
    page = parse_page(fetched.final_url, fetched.text)
    company = NormalizedCompany(
        name=(page.site_name or (page.title or domain).split("|")[0].split(" - ")[0]).strip()[:240] or domain,
        domain=domain, website_url=fetched.final_url, description=page.description,
        source_provider="website_public", source_url=fetched.final_url,
    )
    for link in page.links:
        if "linkedin.com/company" in link:
            company.linkedin_url = link.split("?")[0]
            break
    contacts: list[NormalizedContact] = []
    seen: set[str] = set()
    for link in page.links:
        if not link.lower().startswith("mailto:"):
            continue
        address = link[7:].split("?")[0].strip().lower()
        if not _EMAIL.match(address) or address in seen:
            continue
        seen.add(address)
        local = address.split("@")[0]
        label = "General contact" if local in _GENERIC_LOCALS else local.replace(".", " ").title()
        contacts.append(NormalizedContact(full_name=f"{label} ({address})"[:240], email=address,
                                          source_provider="website_public", source_url=fetched.final_url,
                                          email_state="publicly_listed", raw={"generic": local in _GENERIC_LOCALS}))
    return company, contacts[:10]


def hunter_domain_search(domain: str, limit: int = 10) -> list[NormalizedContact]:
    if not settings.hunter_api_key:
        raise ProviderNotConfiguredError("Hunter is not configured", code="provider_not_configured", details={"provider": "hunter"})
    try:
        with httpx.Client(timeout=settings.data_provider_timeout) as client:
            resp = client.get("https://api.hunter.io/v2/domain-search",
                              params={"domain": domain, "limit": limit, "api_key": settings.hunter_api_key})
    except httpx.HTTPError as exc:
        raise ProviderError("Hunter could not be reached", code="provider_error") from exc
    if resp.status_code != 200:
        raise ProviderError(f"Hunter returned status {resp.status_code}", code="provider_error")
    contacts: list[NormalizedContact] = []
    for item in (resp.json().get("data") or {}).get("emails") or []:
        email = (item.get("value") or "").strip().lower()
        if not _EMAIL.match(email):
            continue
        first, last = item.get("first_name"), item.get("last_name")
        name = " ".join(p for p in (first, last) if p) or email
        sources = item.get("sources") or []
        contacts.append(NormalizedContact(
            full_name=name[:240], email=email, title=item.get("position"), first_name=first, last_name=last,
            seniority=item.get("seniority"), department=item.get("department"), linkedin_url=item.get("linkedin"),
            phone=None,  # personal numbers are not collected from providers
            source_provider="hunter", source_url=(sources[0].get("uri") if sources else None),
            email_state="verified" if (item.get("verification") or {}).get("status") == "valid" else "provider_unverified",
            raw={"confidence": item.get("confidence"), "type": item.get("type"),
                 "provider_verification": (item.get("verification") or {}).get("status")},
        ))
    return contacts


def companies_house_search(query: str, limit: int = 10) -> list[NormalizedCompany]:
    if not settings.companies_house_api_key:
        raise ProviderNotConfiguredError("Companies House is not configured", code="provider_not_configured",
                                         details={"provider": "companies_house"})
    try:
        with httpx.Client(timeout=settings.data_provider_timeout) as client:
            resp = client.get("https://api.company-information.service.gov.uk/search/companies",
                              params={"q": query, "items_per_page": limit},
                              auth=(settings.companies_house_api_key, ""))
    except httpx.HTTPError as exc:
        raise ProviderError("Companies House could not be reached", code="provider_error") from exc
    if resp.status_code != 200:
        raise ProviderError(f"Companies House returned status {resp.status_code}", code="provider_error")
    results = []
    for item in resp.json().get("items") or []:
        number = item.get("company_number")
        results.append(NormalizedCompany(
            name=str(item.get("title") or "").strip()[:240], country="United Kingdom",
            description=item.get("address_snippet"), source_provider="companies_house", source_ref=number,
            source_url=f"https://find-and-update.company-information.service.gov.uk/company/{number}" if number else None,
            raw={"status": item.get("company_status"), "created": item.get("date_of_creation")},
        ))
    return [r for r in results if r.name]

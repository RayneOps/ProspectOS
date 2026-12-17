"""What ProspectOS can honestly say about its data sources and providers.

Registry portals are research candidates only: none is integrated, and nothing here reads them. The provider status
words follow the build pack: candidate, researched, approved, configured, mock-tested, live-tested, production-enabled.
A provider is never shown as live-tested unless a recorded successful call exists in this database.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import AuthContext
from app.models.agents import UsageEvent
from app.models.discovery import CompanyCandidate
from app.models.prospecting import Company, Contact

RESEARCHED_ON = "2026-12-14"

# Taken from docs/product/prospectos-v1/10-AFRICAN-MARKET-INTELLIGENCE.md and 17-COUNTRY-SOURCE-RESEARCH.md.
COUNTRIES = [
    {"country": "Nigeria", "region": "West Africa", "priority": 1, "note": "Primary launch and testing market.",
     "sources": [{"name": "Corporate Affairs Commission (CAC) public search", "url": "https://icrp.cac.gov.ng/", "kind": "official registry",
                  "access": "Public search portal. No public commercial API was confirmed.", "cost": "Not confirmed", "automation": "Not permitted until terms and access are confirmed"}]},
    {"country": "Rwanda", "region": "East Africa", "priority": 2, "note": "Early East African market.",
     "sources": [{"name": "Rwanda Development Board / Office of the Registrar General", "url": "https://urs.rdb.rw/", "kind": "official registry",
                  "access": "Online registration portal. Public bulk API access was not confirmed.", "cost": "Not confirmed", "automation": "Not permitted until terms and access are confirmed"}]},
    {"country": "Kenya", "region": "East Africa", "priority": 3, "note": "East African market.",
     "sources": [{"name": "Business Registration Service / eCitizen", "url": "https://brs.go.ke/fee-schedule-companies-registry/", "kind": "official registry",
                  "access": "Official search (CR12) is an application with a published fee. It is not free bulk access.", "cost": "Paid per search", "automation": "Not permitted"}]},
    {"country": "South Africa", "region": "Southern Africa", "priority": 4, "note": "Southern African market.",
     "sources": [{"name": "CIPC / BizPortal", "url": "https://eservices.cipc.co.za/Search.aspx", "kind": "official registry",
                  "access": "Enterprise search moved to BizPortal and needs a login.", "cost": "Not confirmed", "automation": "Not permitted (login required)"}]},
    {"country": "Egypt", "region": "North Africa", "priority": 5, "note": "North African market.",
     "sources": [{"name": "ITDA Unified Commercial Registry inquiry", "url": "https://itda.gov.eg/en/registry-inquiry-en.html", "kind": "official registry",
                  "access": "Name and status inquiry described as free. Detailed reports are paid.", "cost": "Free inquiry, paid reports", "automation": "Not permitted until terms are confirmed"}]},
    {"country": "Morocco", "region": "North Africa", "priority": 6, "note": "Next expansion priority.",
     "sources": [{"name": "OMPIC DirectInfo", "url": "https://www.directinfo.ma/", "kind": "official registry",
                  "access": "Legal and financial company information. Paid or ordered reports may apply.", "cost": "Paid reports may apply", "automation": "Not permitted"}]},
]
BASELINE_SOURCES = [
    {"name": "CSV you import", "status": "available", "note": "Rows keep their import provenance. Any country can be imported."},
    {"name": "A company's own public website", "status": "available", "note": "Read only where robots.txt allows. Never behind logins, paywalls or CAPTCHAs."},
    {"name": "Brave Search", "status": "researched", "note": "Adapter exists but is not activated. It needs a payment card; waiting for your approval."},
]


def _provider(name: str, purpose: str, configured: bool, live: dict | None, *, cost: str, card: str, note: str, url: str,
              researched: bool = True) -> dict:
    if live and live.get("ok"):
        status = "live-tested"
    elif configured:
        status = "configured"
    else:
        status = "researched" if researched else "candidate"
    return {"name": name, "purpose": purpose, "status": status, "configured": configured, "successful_calls": live["ok"] if live else 0,
            "last_success_at": live["last"] if live else None, "cost": cost, "card_required": card, "note": note, "url": url}


def providers(db: Session, ctx: AuthContext) -> list[dict]:
    rows = (db.query(UsageEvent.model, func.count(), func.max(UsageEvent.occurred_at))
            .filter(UsageEvent.account_id == ctx.account.id, UsageEvent.workspace_id == ctx.workspace.id).group_by(UsageEvent.model).all())
    ai_calls = sum(int(n) for _, n, _ in rows)
    ai_last = max((t for _, _, t in rows if t), default=None)
    ai = {"ok": ai_calls, "last": ai_last.isoformat() if ai_last else None}
    return [
        _provider("NVIDIA NIM", "All AI reading and writing", bool(settings.nvidia_api_key), ai, cost="Free tier / usage-based (price not configured here)",
                  card="Not confirmed", url="https://build.nvidia.com/",
                  note="'Live-tested' here means this workspace has recorded successful AI calls. Model names come from configuration."),
        _provider("Brave Search", "Finding companies on the web", bool(settings.brave_search_api_key), None, cost="$5 per 1,000 requests, with $5 monthly credit",
                  card="Yes, even for the free credit", url="https://api-dashboard.search.brave.com/documentation/pricing",
                  note="Not activated. It needs your approval to use a payment card."),
        _provider("Hunter", "Optional email finding and verification", bool(settings.hunter_api_key), None, cost="Free plan: 50 credits a month",
                  card="No", url="https://help.hunter.io/en/articles/11060999-what-s-included-in-hunter-s-free-plan",
                  note="Optional pilot. African coverage has not been measured."),
        _provider("Companies House (UK)", "UK company registry lookup", bool(settings.companies_house_api_key), None, cost="Free", card="No",
                  url="https://developer.company-information.service.gov.uk/", note="UK only. Not live-tested."),
        _provider("Resend", "Account emails (invites, verification)", bool(settings.resend_api_key), None, cost="Free tier", card="Not confirmed",
                  url="https://resend.com/", note="Not used for outreach. ProspectOS does not send outreach."),
        _provider("Official African registries", "Verification candidates", False, None, cost="Varies", card="n/a", url="",
                  note="Listed under country coverage. Not integrated."),
    ]


def measured_coverage(db: Session, ctx: AuthContext) -> dict:
    """What this workspace actually holds, by country. This is a measure of your data, not of a country's real market."""
    def by_country(model, *flt):
        rows = (db.query(func.coalesce(model.country, "Unknown"), func.count())
                .filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id, *flt).group_by(model.country).all())
        return {k: int(n) for k, n in rows}

    companies = by_country(Company)
    with_site = {k: int(n) for k, n in db.query(func.coalesce(Company.country, "Unknown"), func.count()).filter(
        Company.account_id == ctx.account.id, Company.workspace_id == ctx.workspace.id, Company.domain_normalized.isnot(None)).group_by(Company.country).all()}
    people = by_country(Contact)
    sources = {k: int(n) for k, n in db.query(Company.source_provider, func.count()).filter(
        Company.account_id == ctx.account.id, Company.workspace_id == ctx.workspace.id).group_by(Company.source_provider).all()}
    matrix: dict[str, dict[str, int]] = {}
    for country, industry, n in (db.query(func.coalesce(Company.country, "Unknown"), func.coalesce(Company.industry, "Unknown"), func.count())
                                 .filter(Company.account_id == ctx.account.id, Company.workspace_id == ctx.workspace.id)
                                 .group_by(Company.country, Company.industry).all()):
        matrix.setdefault(country, {})[industry] = int(n)
    priority = {c["country"] for c in COUNTRIES}
    return {"companies_by_country": companies, "companies_with_website_by_country": with_site, "people_by_country": people,
            "companies_by_source": sources, "market_map": matrix, "priority_countries_without_data": sorted(priority - set(companies)),
            "candidates_pending": int(db.query(func.count()).select_from(CompanyCandidate).filter(
                CompanyCandidate.account_id == ctx.account.id, CompanyCandidate.workspace_id == ctx.workspace.id).scalar() or 0)}


def coverage(db: Session, ctx: AuthContext) -> dict:
    return {"researched_on": RESEARCHED_ON, "countries": COUNTRIES, "baseline_sources": BASELINE_SOURCES, "measured": measured_coverage(db, ctx),
            "caveat": "This lists sources that were researched. None of the registry portals is integrated, and nothing here claims full coverage of any country or of Africa. "
                      "Figures under 'measured' count only what is in this workspace.",
            "generated_at": datetime.now(timezone.utc).isoformat()}

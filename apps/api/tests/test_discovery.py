from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.errors import AppError, ValidationAppError
from app.ai.structured import StructuredResult
from app.services import discovery, search_providers
from app.services.search_providers import SearchHit
from app.services.web_fetch import FetchedPage

CSV = "Company,Website,Country\nAcme Clinics,https://www.acme-clinics.example/,Nigeria\nBeta Ltd,beta.example,Kenya\nNo Site,,\n,,\n=cmd|' /C calc'!A0,evil.example,Ghana\n"

PAGE = ("<html><head><title>Acme Clinics - Private healthcare</title><meta name='description' content='Private clinics in Lagos.'></head>"
        "<body><h1>Acme Clinics</h1><p>Acme Clinics runs private clinics across Lagos, Nigeria since 2012.</p></body></html>")


def _fake_fetch(pages):
    def fetch(url):
        for key, value in pages.items():
            if key in url:
                if isinstance(value, Exception):
                    raise value
                return FetchedPage(url=url, final_url=url, status_code=200, content_type="text/html", text=value, truncated=False)
        raise AppError("down", code="fetch_failed")
    return fetch


@pytest.fixture
def ai(monkeypatch):
    state = {"data": {
        "is_company": True, "company_name": "Acme Clinics", "description": "Runs clinics.", "industry": "Healthcare",
        "country": "Nigeria", "city": "Lagos", "employee_range": "500-1000",
        "field_evidence": {"industry": "Private healthcare", "country": "Lagos, Nigeria since 2012",
                           "city": None, "employee_range": "we employ 700 people"},
        "fit": "strong", "fit_reasons": [{"statement": "Runs clinics", "evidence": "runs private clinics across Lagos"}]}}
    monkeypatch.setattr(settings, "nvidia_api_key", "stub")
    monkeypatch.setattr(discovery, "structured_completion",
                        lambda *a, **k: StructuredResult(data=state["data"], model="stub", prompt_tokens=1, completion_tokens=1))
    return state


def _wait_run(actor, run):
    body = actor.get(f"/research/runs/{run['id']}").json()
    assert body["status"] == "succeeded", body
    return body


def test_csv_import_dedupes_reports_bad_rows_and_is_private(register):
    a, b = register("A"), register("B")
    first = a.post("/discovery/candidates/import-csv", json={"csv_text": CSV}).json()
    assert first["created"] == 4 and first["invalid_count"] == 1 and first["invalid"][0]["row"] == 5
    again = a.post("/discovery/candidates/import-csv", json={"csv_text": CSV}).json()
    assert again["created"] == 0 and again["duplicates"] == 4
    page = a.get("/discovery/candidates").json()
    assert page["total"] == 4 and {"items", "total", "page", "page_size"} <= page.keys()
    assert all(c["verification_status"] == "user_provided" and c["source_provider"] == "csv_import" for c in page["items"])
    assert b.get("/discovery/candidates").json()["total"] == 0
    assert b.get(f"/discovery/candidates?q=acme").json()["total"] == 0


def test_csv_needs_a_usable_header_and_respects_limits(register, monkeypatch):
    actor = register()
    assert actor.post("/discovery/candidates/import-csv", json={"csv_text": "foo,bar\n1,2\n"}).status_code == 422
    monkeypatch.setattr(settings, "discovery_csv_max_rows", 1)
    r = actor.post("/discovery/candidates/import-csv", json={"csv_text": "name\nA\nB\n"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "csv_too_large"


def test_export_neutralises_spreadsheet_formulas(register):
    actor = register()
    actor.post("/discovery/candidates/import-csv", json={"csv_text": CSV})
    text = actor.client.get("/api/v1/discovery/candidates/export.csv", headers=actor.headers).text
    assert "'=cmd" in text and "\n=cmd" not in text


def test_websites_are_read_and_only_quoted_facts_are_kept(register, monkeypatch, ai):
    actor = register()
    monkeypatch.setattr(discovery, "fetch_page", _fake_fetch({"acme.example": PAGE, "gone.example": AppError("x", code="robots_disallowed")}))
    r = actor.post("/discovery/candidates/from-urls", json={"urls": ["https://acme.example/", "https://gone.example/", "https://down.example/"]})
    assert r.status_code == 202, r.text
    run = _wait_run(actor, r.json())
    report = run["input"]["report"] if "input" in run else None
    page = actor.get("/discovery/candidates").json()
    assert page["total"] == 1
    c = page["items"][0]
    assert c["verification_status"] == "website_confirmed" and c["name"] == "Acme Clinics" and c["domain"] == "acme.example"
    assert c["industry"] == "Healthcare" and c["country"] == "Nigeria"
    assert c["employee_range"] is None and c["unverified"]["employee_range"] == "500-1000"  # quote not on the page
    assert c["city"] is None and c["unverified"]["city"] == "Lagos"  # no quote given
    assert {e["field"] for e in c["evidence"]} >= {"industry", "country"}
    assert "blocked by robots.txt" in run["summary"] and "could not be read" in run["summary"]


def test_a_quote_that_does_not_say_the_value_is_not_evidence(register, monkeypatch, ai):
    actor = register()
    monkeypatch.setattr(discovery, "fetch_page", _fake_fetch({"acme.example": PAGE}))
    ai["data"] = {**ai["data"], "country": "Brazil", "field_evidence": {**ai["data"]["field_evidence"], "country": "Acme Clinics runs private clinics"}}
    _wait_run(actor, actor.post("/discovery/candidates/from-urls", json={"urls": ["https://acme.example/"]}).json())
    c = actor.get("/discovery/candidates").json()["items"][0]
    assert c["country"] is None and c["unverified"]["country"] == "Brazil"  # the quote is on the page but never mentions Brazil


def test_fit_claim_without_a_quote_is_downgraded_and_non_companies_are_dropped(register, monkeypatch, ai):
    actor = register()
    monkeypatch.setattr(discovery, "fetch_page", _fake_fetch({"acme.example": PAGE}))
    ai["data"] = {**ai["data"], "fit_reasons": [{"statement": "x", "evidence": "a quote that is not on the page"}]}
    icp = actor.post("/icps", json={"name": "Clinics", "description": None, "content": {"summary": "Clinics", "industries": ["healthcare"], "regions": ["Nigeria"]}}).json()
    _wait_run(actor, actor.post("/discovery/candidates/from-urls", json={"urls": ["https://acme.example/"], "icp_id": icp["id"]}).json())
    assert actor.get("/discovery/candidates").json()["items"][0]["fit"] == "unclear"

    actor2 = register("B")
    ai["data"] = {"is_company": False}
    run = _wait_run(actor2, actor2.post("/discovery/candidates/from-urls", json={"urls": ["https://acme.example/"]}).json())
    assert actor2.get("/discovery/candidates").json()["total"] == 0 and "not a company site" in run["summary"]


def test_rerun_does_not_duplicate_and_saved_companies_are_not_refound(register, monkeypatch, ai):
    actor = register()
    monkeypatch.setattr(discovery, "fetch_page", _fake_fetch({"acme.example": PAGE}))
    body = {"urls": ["https://acme.example/"]}
    _wait_run(actor, actor.post("/discovery/candidates/from-urls", json=body).json())
    run2 = _wait_run(actor, actor.post("/discovery/candidates/from-urls", json=body).json())
    assert actor.get("/discovery/candidates").json()["total"] == 1 and "1 already known" in run2["summary"]
    cand = actor.get("/discovery/candidates").json()["items"][0]
    saved = actor.patch(f"/discovery/candidates/{cand['id']}", json={"state": "saved"})
    assert saved.status_code == 200 and saved.json()["company_id"]
    companies = actor.get("/prospecting/companies").json()
    assert len(companies) == 1 and companies[0]["name"] == "Acme Clinics"
    run3 = _wait_run(actor, actor.post("/discovery/candidates/from-urls", json=body).json())
    assert "1 already saved" in run3["summary"]


def test_excluded_candidate_stays_excluded_on_rerun(register, monkeypatch, ai):
    actor = register()
    monkeypatch.setattr(discovery, "fetch_page", _fake_fetch({"acme.example": PAGE}))
    body = {"urls": ["https://acme.example/"]}
    _wait_run(actor, actor.post("/discovery/candidates/from-urls", json=body).json())
    cand = actor.get("/discovery/candidates").json()["items"][0]
    actor.patch(f"/discovery/candidates/{cand['id']}", json={"state": "excluded"})
    _wait_run(actor, actor.post("/discovery/candidates/from-urls", json=body).json())
    assert actor.get("/discovery/candidates?state=new").json()["total"] == 0
    assert actor.get("/discovery/candidates?state=excluded").json()["total"] == 1


def test_search_run_needs_a_provider_and_uses_it_when_present(register, monkeypatch, ai):
    actor = register()
    search = actor.post("/discovery/searches", json={"name": "Clinics", "criteria": {"query": "private clinics Lagos"}}).json()
    assert actor.get("/discovery/status").json()["search_configured"] is False
    r = actor.post(f"/discovery/searches/{search['id']}/run")
    assert r.status_code == 409 and r.json()["error"]["code"] == "search_provider_not_configured"

    class Stub:
        key = "stub_search"
        def search(self, query, *, country, count):
            return [SearchHit("https://acme.example/", "Acme", "s"), SearchHit("https://www.linkedin.com/company/acme", "x", "s")]

    monkeypatch.setattr(search_providers, "get_search_provider", lambda: Stub())
    monkeypatch.setattr(discovery, "require_search_provider", lambda: Stub())
    import app.api.v1.discovery as api_mod
    monkeypatch.setattr(api_mod, "require_search_provider", lambda: Stub())
    monkeypatch.setattr(discovery, "fetch_page", _fake_fetch({"acme.example": PAGE}))
    run = _wait_run(actor, actor.post(f"/discovery/searches/{search['id']}/run").json())
    item = actor.get("/discovery/candidates").json()["items"][0]
    assert item["source_provider"] == "stub_search" and item["search_id"] == search["id"]
    assert actor.get("/discovery/searches").json()[0]["run_count"] == 1


def test_discovery_actions_are_gated_and_scoped(register, monkeypatch):
    monkeypatch.setattr(settings, "beta_require_approval", True)
    pending = register()
    r = pending.post("/discovery/candidates/from-urls", json={"urls": ["https://acme.example/"]})
    assert r.status_code == 403 and r.json()["error"]["code"] == "beta_approval_required"
    assert pending.post("/discovery/candidates/import-csv", json={"csv_text": "name\nA\n"}).status_code == 200  # free
    other = register("B")
    cand = pending.get("/discovery/candidates").json()["items"][0]
    assert other.patch(f"/discovery/candidates/{cand['id']}", json={"state": "saved"}).status_code == 404

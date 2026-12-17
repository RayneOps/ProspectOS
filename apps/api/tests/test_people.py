from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text

from app.ai.structured import StructuredResult
from app.core.config import settings
from app.core.errors import AppError
from app.db.session import engine
from app.services import people, providers
from app.services.web_fetch import FetchedPage

HOME = "<html><head><title>Acme Clinics</title></head><body><a href='/team'>Our team</a><p>Acme Clinics, Lagos.</p></body></html>"
TEAM = ("<html><head><title>Our team</title></head><body><h1>Leadership</h1>"
        "<p>Ada Obi is our Chief Executive Officer and founded Acme Clinics in 2012.</p>"
        "<p>Tunde Bello, Head of Operations, runs our clinic network.</p>"
        "<p>Mary Customer from Other Co said: great service.</p></body></html>")


def _pages(extra=None):
    pages = {"/team": TEAM, "acme.example": HOME, **(extra or {})}

    def fetch(url):
        for key in ("/team", "acme.example"):
            if key in url:
                return FetchedPage(url=url, final_url=url, status_code=200, content_type="text/html", text=pages[key], truncated=False)
        raise AppError("down", code="fetch_failed")
    return fetch


@pytest.fixture
def ai(monkeypatch):
    state = {"people": [
        {"name": "Ada Obi", "title": "Chief Executive Officer", "quote": "Ada Obi is our Chief Executive Officer"},
        {"name": "Tunde Bello", "title": "Head of Operations", "quote": "Tunde Bello, Head of Operations, runs our clinic network"},
        {"name": "Invented Person", "title": "CTO", "quote": "Invented Person is our CTO and lives in Abuja"},  # not on the page
        {"name": "Mary Customer", "title": "Founder", "quote": "Mary Customer from Other Co said"},  # title not in quote
    ]}
    monkeypatch.setattr(settings, "nvidia_api_key", "stub")
    monkeypatch.setattr(people, "structured_completion",
                        lambda *a, **k: StructuredResult(data={"people": state["people"]} if "Our team" in a[1] or "Leadership" in a[1] else {"people": []},
                                                         model="stub", prompt_tokens=1, completion_tokens=1))
    monkeypatch.setattr(people, "fetch_page", _pages())
    return state


def _company(actor):
    return actor.post("/prospecting/companies", json={"domain": "acme.example", "name": "Acme Clinics"}).json()


def _discover(actor, company):
    r = actor.post("/people/discover", json={"company_id": company["id"]})
    assert r.status_code == 202, r.text
    run = actor.get(f"/research/runs/{r.json()['id']}").json()
    assert run["status"] == "succeeded", run
    return run


def test_people_are_found_only_with_quotes_and_nothing_is_guessed(register, ai):
    actor = register()
    company = _company(actor)
    run = _discover(actor, company)
    items = actor.get(f"/people?company_id={company['id']}").json()["items"]
    names = {p["full_name"]: p for p in items}
    assert set(names) == {"Ada Obi", "Tunde Bello", "Mary Customer"}  # the invented person is dropped
    assert names["Ada Obi"]["title"] == "Chief Executive Officer" and names["Ada Obi"]["seniority"] == "c_level"
    assert names["Ada Obi"]["provenance"]["seniority"]["inferred"] is True
    assert names["Ada Obi"]["association"][0]["quote"].startswith("Ada Obi is our Chief")
    assert names["Mary Customer"]["title"] is None  # the quote does not support the claimed title
    assert all(p["email"] is None and p["email_state"] == "unknown" for p in items)  # addresses are never guessed
    assert "not supported by a quote" in run["summary"]


def test_an_address_printed_beside_a_person_is_kept_as_publicly_listed(register, ai, monkeypatch):
    team = TEAM.replace("Ada Obi is our Chief Executive Officer", "Ada Obi, ada@acme.example, is our Chief Executive Officer")
    monkeypatch.setattr(people, "fetch_page", _pages({"/team": team}))
    ai["people"] = [{"name": "Ada Obi", "title": "Chief Executive Officer", "quote": "Ada Obi, ada@acme.example, is our Chief Executive Officer"}]
    actor = register()
    _discover(actor, _company(actor))
    ada = actor.get("/people").json()["items"][0]
    assert ada["email"] == "ada@acme.example" and ada["email_state"] == "publicly_listed"
    assert ada["provenance"]["email"]["source"] == "website_public"


def test_rediscovery_is_deduplicated_and_disagreements_are_kept_for_review(register, ai, monkeypatch):
    actor = register()
    company = _company(actor)
    _discover(actor, company)
    run2 = _discover(actor, company)
    assert actor.get("/people").json()["total"] == 3 and "already known" in run2["summary"]

    ai["people"] = [{"name": "Ada Obi", "title": "Chair of the Board", "quote": "Ada Obi is our Chief Executive Officer"}]
    # the page still says CEO, so a different title can only come from another source: use the CSV path
    prev = actor.post("/people/import-csv/preview", json={"csv_text": "Name,Job Title,Email,Company\nAda Obi,Chair,ada@acme.example,Acme Clinics\n"}).json()
    assert prev["suggested_mapping"] == {"full_name": "Name", "title": "Job Title", "email": "Email", "company": "Company"}
    done = actor.post("/people/import-csv", json={"csv_text": "Name,Job Title,Email,Company\nAda Obi,Chair,ada@acme.example,Acme Clinics\n", "mapping": prev["suggested_mapping"]}).json()
    assert done["conflict"] == 1 or done["enriched"] == 1
    ada = next(p for p in actor.get("/people?q=Ada").json()["items"])
    assert ada["title"] == "Chief Executive Officer" and ada["email"] == "ada@acme.example"
    assert ada["conflicts"][0]["field"] == "title" and ada["conflicts"][0]["incoming"] == "Chair"
    assert ada["email_state"] == "unknown"  # an address from a file is not verified

    fixed = actor.post(f"/people/{ada['id']}/conflicts/0/resolve", json={"choice": "incoming"}).json()
    assert fixed["title"] == "Chair" and fixed["conflicts"] == []


def test_email_conflict_is_flagged_not_overwritten(register):
    actor = register()
    company = _company(actor)
    csv1 = "Name,Email,Company\nBen Ade,ben@acme.example,Acme Clinics\n"
    csv2 = "Name,Email,Company\nBen Ade,b.ade@acme.example,Acme Clinics\n"
    mapping = {"full_name": "Name", "email": "Email", "company": "Company"}
    actor.post("/people/import-csv", json={"csv_text": csv1, "mapping": mapping})
    r = actor.post("/people/import-csv", json={"csv_text": csv2, "mapping": mapping}).json()
    assert r["conflict"] == 1
    ben = actor.get("/people?q=Ben").json()["items"][0]
    assert ben["email"] == "ben@acme.example" and ben["email_state"] == "conflicting"
    fixed = actor.post(f"/people/{ben['id']}/conflicts/0/resolve", json={"choice": "existing"}).json()
    assert fixed["email"] == "ben@acme.example" and fixed["email_state"] == "unknown" and fixed["conflicts"] == []


def test_csv_mapping_rows_and_isolation(register):
    a, b = register("A"), register("B")
    company = _company(a)
    mapping = {"full_name": "Name", "email": "Email", "company": "Company"}
    csv_text = "Name,Email,Company\nCy One,not-an-email,Acme Clinics\n,,Acme Clinics\nDee Two,dee@acme.example,Unknown Ltd\nEve Three,eve@acme.example,Acme Clinics\n"
    r = a.post("/people/import-csv", json={"csv_text": csv_text, "mapping": mapping}).json()
    assert r["created"] == 1 and r["problem_count"] == 3
    assert {p["row"] for p in r["problems"]} == {2, 3, 4}
    assert a.post("/people/import-csv", json={"csv_text": csv_text, "mapping": {"full_name": "Nope"}}).status_code == 422
    assert b.get("/people").json()["total"] == 0
    person = a.get("/people").json()["items"][0]
    assert b.post(f"/people/{person['id']}/suppress", json={"reason": "objection"}).status_code == 404
    assert b.delete(f"/people/{person['id']}").status_code == 404


def test_relevance_is_a_separate_lens_and_sorts_results():
    assert people.role_relevance("Head of Operations", ["Head of Operations"])[0] == "strong"
    assert people.role_relevance("Operations Director", ["Head of Operations"])[0] == "partial"
    assert people.role_relevance("Chief Executive Officer", ["Head of Operations"])[0] == "weak"
    assert people.role_relevance(None, ["Head of Operations"])[0] == "unclear"
    assert people.role_relevance("Anything", []) == (None, None)
    # abbreviations and punctuation do not hide a match
    assert people.role_relevance("Co-founder & CEO", ["Chief Executive Officer"])[0] == "strong"
    assert people.role_relevance("Head of Technical Ops", ["Head of Operations"])[0] == "partial"
    assert people.role_relevance("VP Sales", ["Vice President of Sales"])[0] in ("strong", "partial")
    assert people.infer_seniority("Co-founder & CEO") == "owner" and people.infer_function("CFO") == "finance"


def test_people_list_ranks_by_target_roles_and_filters(register, ai):
    actor = register()
    company = _company(actor)
    _discover(actor, company)
    items = actor.get("/people?target_roles=Head of Operations").json()["items"]
    assert items[0]["full_name"] == "Tunde Bello" and items[0]["role_relevance"] == "strong"
    assert [p["full_name"] for p in actor.get("/people?target_roles=Head of Operations&relevance=weak").json()["items"]] == ["Ada Obi"]
    icp = actor.post("/icps", json={"name": "x", "description": None, "content": {"summary": "s", "buyer_roles": ["Chief Executive Officer"]}}).json()
    top = actor.get(f"/people?icp_id={icp['id']}").json()["items"][0]
    assert top["full_name"] == "Ada Obi"
    assert actor.get("/people?seniority=c_level").json()["total"] == 1


def test_suppression_and_deletion_keep_people_from_coming_back(register):
    actor = register()
    _company(actor)
    mapping = {"full_name": "Name", "email": "Email", "company": "Company"}
    csv_text = "Name,Email,Company\nFay Four,fay@acme.example,Acme Clinics\nGus Five,gus@acme.example,Acme Clinics\n"
    actor.post("/people/import-csv", json={"csv_text": csv_text, "mapping": mapping})
    people_ = {p["full_name"]: p for p in actor.get("/people").json()["items"]}
    assert actor.post(f"/people/{people_['Fay Four']['id']}/suppress", json={"reason": "objection"}).status_code == 204
    assert actor.delete(f"/people/{people_['Gus Five']['id']}").status_code == 204
    assert actor.get("/people").json()["total"] == 0 and actor.get("/people?include_suppressed=true").json()["total"] == 1
    again = actor.post("/people/import-csv", json={"csv_text": csv_text, "mapping": mapping}).json()
    assert again["suppressed"] == 2 and again["created"] == 0


def test_old_addresses_show_as_outdated(register):
    actor = register()
    _company(actor)
    actor.post("/people/import-csv", json={"csv_text": "Name,Email,Company\nHal Six,hal@acme.example,Acme Clinics\n",
                                           "mapping": {"full_name": "Name", "email": "Email", "company": "Company"}})
    with engine.begin() as c:
        c.execute(text("UPDATE contacts SET data_freshness_at = now() - interval '200 days'"))
    assert actor.get("/people").json()["items"][0]["email_state"] == "outdated"
    assert actor.get("/people?email_state=outdated").json()["total"] == 1
    assert actor.get("/people?email_state=unknown").json()["total"] == 0


def test_hunter_only_counts_as_verified_when_hunter_says_so(monkeypatch):
    payload = {"data": {"emails": [
        {"value": "a@acme.example", "first_name": "A", "last_name": "One", "verification": {"status": "valid"}},
        {"value": "b@acme.example", "first_name": "B", "last_name": "Two", "verification": {"status": "accept_all"}},
        {"value": "c@acme.example", "first_name": "C", "last_name": "Three"}]}}

    class FakeClient:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, *a, **k): return httpx.Response(200, json=payload)

    monkeypatch.setattr(settings, "hunter_api_key", "k")
    monkeypatch.setattr(providers.httpx, "Client", FakeClient)
    states = {c.email: c.email_state for c in providers.hunter_domain_search("acme.example")}
    assert states == {"a@acme.example": "verified", "b@acme.example": "provider_unverified", "c@acme.example": "provider_unverified"}


def test_people_discovery_is_gated_and_scoped(register, monkeypatch):
    monkeypatch.setattr(settings, "beta_require_approval", True)
    pending = register()
    company = _company(pending)
    r = pending.post("/people/discover", json={"company_id": company["id"]})
    assert r.status_code == 403 and r.json()["error"]["code"] == "beta_approval_required"
    other = register("B")
    assert other.post("/people/discover", json={"company_id": company["id"]}).status_code == 404

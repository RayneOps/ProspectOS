from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.ai.structured import StructuredResult
from app.core.config import settings
from app.core.errors import AppError
from app.services import opportunity
from app.services.web_fetch import FetchedPage


def _d(days_ago: int) -> str:
    d = date.today() - timedelta(days=days_ago)
    return f"{d.day} {d.strftime('%B %Y')}"


def _page(extra=""):
    return ("<html><head><title>Acme Clinics</title></head><body><a href='/careers'>Careers</a>"
            "<p>Acme Clinics runs private clinics across Lagos.</p>" + extra + "</body></html>")


@pytest.fixture
def env(monkeypatch):
    state = {"pages": {"acme.example": _page()}, "ai": {}}

    def fetch(url):
        for key, html in state["pages"].items():
            if key in url:
                if isinstance(html, Exception):
                    raise html
                return FetchedPage(url=url, final_url=url, status_code=200, content_type="text/html", text=html, truncated=False)
        raise AppError("down", code="fetch_failed")

    monkeypatch.setattr(settings, "nvidia_api_key", "stub")
    monkeypatch.setattr(opportunity, "fetch_page", fetch)
    monkeypatch.setattr(opportunity, "structured_completion",
                        lambda *a, **k: StructuredResult(data=state["ai"], model="stub", prompt_tokens=1, completion_tokens=1))
    return state


def _icp(actor, **content):
    body = {"summary": "Private clinics", "industries": ["healthcare"], "regions": ["Nigeria"], "company_sizes": ["50-200 employees"],
            "buyer_roles": ["Head of Operations"], "pain_points": ["Paper-based patient records"], "exclusions": ["government"], **content}
    icp = actor.post("/icps", json={"name": "Clinics", "description": None, "content": body}).json()
    assert actor.post(f"/icps/{icp['id']}/status", json={"status": "active"}).status_code in (200, 204)
    return icp


def _company(actor, **kw):
    body = {"domain": "acme.example", "name": "Acme Clinics", "country": "Nigeria", "industry": "Healthcare", "employee_range": "100-150", **kw}
    r = actor.post("/prospecting/companies", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _assess(actor, company, icp):
    r = actor.post("/opportunities/assess", json={"company_id": company["id"], "icp_id": icp["id"]})
    assert r.status_code == 202, r.text
    run = actor.get(f"/research/runs/{r.json()['id']}").json()
    assert run["status"] == "succeeded", run
    return actor.get("/opportunities").json()["items"][0], run


def _detail(actor, summary):
    return actor.get(f"/opportunities/{summary['id']}").json()


NEED = {"pain_point": "Paper-based patient records", "statement": "Still keeps paper files",
        "quote": "Patient records are still kept on paper files", "url": "https://acme.example/"}


def _ai_page(env, signals=()):
    env["pages"]["acme.example"] = _page("<p>Patient records are still kept on paper files in every clinic.</p>"
                                         + "".join(f"<p>{s}</p>" for s in signals))


def test_high_likelihood_needs_fit_need_and_recent_credible_signals(register, env):
    actor = register()
    s1, s2 = f"We are hiring a Head of Operations, posted {_d(20)}", f"Acme Clinics opened a new clinic in Abuja on {_d(40)}"
    _ai_page(env, [s1, s2])
    env["ai"] = {"need_evidence": [NEED], "buying_signals": [
        {"type": "hiring", "statement": "Hiring ops lead", "quote": s1, "url": "https://acme.example/"},
        {"type": "expansion", "statement": "New clinic", "quote": s2, "url": "https://acme.example/"}], "offer_angle": "Digital records."}
    summary, run = _assess(actor, _company(actor), _icp(actor))
    rep = _detail(actor, summary)["report"]
    assert summary["likelihood"] == "high" and summary["company_fit"] == "strong"
    assert [s["recent"] for s in rep["buying_signals"]] == [True, True]
    assert rep["need_evidence"][0]["quote"] and rep["offer_angle"] == "Digital records."
    assert "not a prediction" in rep["likelihood"]["explanation"] and "will buy" not in rep["likelihood"]["explanation"].replace("will buy.", "")
    assert set(rep) >= {"company_fit", "contact_fit", "need_evidence", "buying_signals", "likelihood", "data_confidence", "sources", "unknowns", "risks"}
    assert "high" in run["summary"]


def test_moderate_when_intent_and_timing_are_not_established(register, env):
    actor = register()
    _ai_page(env)
    env["ai"] = {"need_evidence": [NEED], "buying_signals": []}
    summary, _ = _assess(actor, _company(actor), _icp(actor))
    rep = _detail(actor, summary)["report"]
    assert summary["likelihood"] == "moderate", (rep["likelihood"], rep["company_fit"], rep["data_confidence"], rep["need_evidence"], rep["evidence_gathering"])
    assert any("fit alone does not show intent" in r for r in rep["risks"])
    assert any("Timing" in u for u in rep["unknowns"])


def test_undated_or_stale_signals_do_not_make_it_high(register, env):
    actor = register()
    old = f"Acme Clinics hired two nurses in {_d(900)}"
    undated = "We are expanding to a second city"
    _ai_page(env, [old, undated])
    env["ai"] = {"need_evidence": [NEED], "buying_signals": [
        {"type": "hiring", "statement": "old", "quote": old, "url": "https://acme.example/"},
        {"type": "expansion", "statement": "undated", "quote": undated, "url": "https://acme.example/"}]}
    summary, _ = _assess(actor, _company(actor), _icp(actor))
    assert summary["likelihood"] == "moderate"


def test_invented_evidence_is_dropped_and_cannot_raise_the_category(register, env):
    actor = register()
    _ai_page(env)
    env["ai"] = {"need_evidence": [{**NEED, "quote": "They urgently need a new system and have budget approved"}],
                 "buying_signals": [{"type": "procurement", "statement": "tender", "quote": "Tender issued on 1 June 2026", "url": "https://acme.example/"},
                                    {"type": "funding", "statement": "x", "quote": "Raised funding", "url": "https://elsewhere.example/"}],
                 "hypotheses": [{"statement": "May struggle with paper records"}]}
    summary, run = _assess(actor, _company(actor), _icp(actor))
    rep = _detail(actor, summary)["report"]
    assert rep["need_evidence"] == [] and rep["buying_signals"] == [] and summary["likelihood"] == "possible"
    assert rep["hypotheses"] == ["May struggle with paper records"]  # kept, but labelled and never counted
    assert rep["evidence_gathering"]["rejected"] == 3


def test_low_when_the_company_matches_an_exclusion_or_misses_the_icp(register, env):
    actor = register()
    icp = _icp(actor)
    env["ai"] = {}
    excluded = _company(actor, domain="gov.example", name="State Government Hospital", description="A government hospital")
    summary, _ = _assess(actor, excluded, icp)
    rep = _detail(actor, summary)["report"]
    assert summary["company_fit"] == "excluded" and summary["likelihood"] == "low" and rep["company_fit"]["exclusions_hit"] == ["government"]
    miss = _company(actor, domain="other.example", name="Other Co", country="Kenya", industry="Mining", employee_range="5000+")
    summary2, _ = _assess(actor, miss, icp)
    assert summary2["company_fit"] == "weak" and summary2["likelihood"] == "low"


def test_cannot_assess_when_little_is_known(register, env):
    actor = register()
    env["ai"] = {}
    bare = actor.post("/prospecting/companies", json={"name": "Mystery Ltd"}).json()
    summary, _ = _assess(actor, bare, _icp(actor))
    rep = _detail(actor, summary)["report"]
    assert summary["company_fit"] == "unclear" and summary["likelihood"] == "cannot_assess" and summary["data_confidence"] == "low"
    assert any("website" in u.lower() for u in rep["unknowns"])


def test_possible_when_the_fit_is_only_partial(register, env):
    actor = register()
    _ai_page(env)
    env["ai"] = {"need_evidence": [NEED]}
    company = _company(actor, country=None, employee_range=None)  # only industry is known
    summary, _ = _assess(actor, company, _icp(actor))
    assert summary["company_fit"] == "partial" and summary["likelihood"] == "possible"


def test_region_groups_and_sizes_are_compared_honestly():
    c = type("C", (), dict(source_provider="manual", raw_data={}, industry="Healthcare", country="Ghana", employee_range="10 to 40",
                           employee_count=None, description=None, name="X"))()
    rows, hits = opportunity._criteria(c, {"industries": ["health"], "regions": ["West Africa"], "company_sizes": ["50-200"]})
    status = {r["criterion"]: r["status"] for r in rows}
    assert status == {"industry": "match", "region": "match", "company size": "mismatch"} and hits == []
    c.country = "Brazil"
    rows, _ = opportunity._criteria(c, {"regions": ["West Africa"]})
    assert rows[0]["status"] == "mismatch"  # Brazil is clearly outside the group
    rows, _ = opportunity._criteria(c, {"regions": ["Greater Lagos area"]})
    assert rows[0]["status"] == "unknown"  # a region the system cannot resolve: no claim either way


def test_policy_is_fixed_and_caps_on_low_confidence():
    good = {"quote": "q", "date": "2026-01-01", "recent": True}
    assert opportunity.likelihood("strong", [{"quote": "q"}], [good, good], "high")["category"] == "high"
    assert opportunity.likelihood("strong", [{"quote": "q"}], [good, good], "low")["category"] == "possible"
    assert opportunity.likelihood("strong", [], [good, good], "high")["category"] == "possible"
    undated = {"quote": "q", "date": None, "recent": False}
    assert opportunity.likelihood("strong", [{"quote": "q"}], [undated, undated, undated], "high")["category"] == "moderate"
    assert opportunity.likelihood("strong", [{"quote": "q"}], [{"quote": "q", "date": "2020-01-01", "recent": False}] * 3, "high")["category"] == "moderate"


def test_date_parser_reads_only_dates_written_in_the_quote():
    assert opportunity.find_date("posted on 3 March 2024") == date(2024, 3, 3)
    assert opportunity.find_date("March 14, 2024 update") == date(2024, 3, 14)
    assert opportunity.find_date("published 2024-05-02") == date(2024, 5, 2)
    assert opportunity.find_date("in March 2024") == date(2024, 3, 1)
    assert opportunity.find_date("we are hiring now") is None
    assert opportunity.find_date("on 1 January 2999") is None


def test_user_signals_count_only_with_source_and_date(register, env):
    actor = register()
    _ai_page(env)
    env["ai"] = {"need_evidence": [NEED]}
    company, icp = _company(actor), _icp(actor)
    for desc in ("Won a tender", "Announced expansion"):
        r = actor.post("/opportunities/signals", json={"company_id": company["id"], "signal_type": "procurement", "description": desc,
                                                       "source_url": "https://news.example/a", "signal_date": (date.today() - timedelta(days=10)).isoformat()})
        assert r.status_code == 201, r.text
    summary, _ = _assess(actor, company, icp)
    rep = _detail(actor, summary)["report"]
    assert summary["likelihood"] == "high" and all(s["origin"] == "added by you" for s in rep["buying_signals"])
    undated = actor.post("/opportunities/signals", json={"company_id": company["id"], "description": "Heard they might expand"}).json()
    assert actor.delete(f"/opportunities/signals/{undated['id']}").status_code == 204
    assert actor.post("/opportunities/signals", json={"company_id": company["id"], "description": "x y z", "signal_date": "2999-01-01"}).status_code == 422


def test_contact_fit_is_separate_and_acceptance_creates_a_lead(register, env):
    actor = register()
    _ai_page(env)
    env["ai"] = {"need_evidence": [NEED]}
    company, icp = _company(actor), _icp(actor)
    summary, _ = _assess(actor, company, icp)
    rep = _detail(actor, summary)["report"]
    assert summary["contact_fit"] == "gap" and rep["contact_fit"]["gap"] is True and "find a decision-maker" in rep["recommended_channel"]
    accepted = actor.post(f"/opportunities/{summary['id']}/decision", json={"decision": "accepted", "reason": "Good fit"}).json()
    assert accepted["lead_id"] is None  # no contact to make a lead from

    actor.post("/prospecting/contacts", json={"company_id": company["id"], "full_name": "Tunde Bello", "title": "Head of Operations", "email": "tunde@acme.example"})
    summary2, _ = _assess(actor, company, icp)
    rep2 = _detail(actor, summary2)["report"]
    assert summary2["contact_fit"] == "strong" and rep2["contact_fit"]["best"]["name"] == "Tunde Bello"
    assert "Email Tunde Bello" in rep2["recommended_channel"] and "not independently verified" in rep2["recommended_channel"]
    done = actor.post(f"/opportunities/{summary2['id']}/decision", json={"decision": "accepted"}).json()
    assert done["lead_id"] and actor.get("/prospecting/leads").json()[0]["id"] == done["lead_id"]
    # the decision is recorded; the assessment itself is unchanged
    after = _detail(actor, summary2)
    assert after["decision"] == "accepted" and after["likelihood"] == summary2["likelihood"]
    assert actor.post(f"/opportunities/{summary2['id']}/decision", json={"decision": "rejected"}).status_code == 200


def test_reassessing_keeps_history_and_lists_latest(register, env):
    actor = register()
    env["ai"] = {}
    company, icp = _company(actor), _icp(actor)
    _assess(actor, company, icp)
    _assess(actor, company, icp)
    assert actor.get("/opportunities").json()["total"] == 1 and actor.get("/opportunities?history=true").json()["total"] == 2


def test_an_icp_must_be_active_and_everything_is_scoped_and_gated(register, env, monkeypatch):
    actor, other = register(), register("B")
    company = _company(actor)
    draft = actor.post("/icps", json={"name": "Draft", "description": None, "content": {"summary": "s"}}).json()
    r = actor.post("/opportunities/assess", json={"company_id": company["id"], "icp_id": draft["id"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "icp_not_active"
    icp = _icp(actor)
    env["ai"] = {}
    summary, _ = _assess(actor, company, icp)
    assert other.get(f"/opportunities/{summary['id']}").status_code == 404
    assert other.post("/opportunities/assess", json={"company_id": company["id"], "icp_id": icp["id"]}).status_code == 404
    assert other.post(f"/opportunities/{summary['id']}/decision", json={"decision": "rejected"}).status_code == 404
    assert other.get("/opportunities").json()["total"] == 0
    monkeypatch.setattr(settings, "beta_require_approval", True)
    pending = register("C")
    c2 = _company(pending)
    r = pending.post("/opportunities/assess", json={"company_id": c2["id"], "icp_id": _icp(pending)["id"]})
    assert r.status_code == 403 and r.json()["error"]["code"] == "beta_approval_required"


def test_blocked_website_is_reported_not_guessed(register, env):
    actor = register()
    env["pages"]["acme.example"] = AppError("blocked", code="robots_disallowed")
    env["ai"] = {}
    summary, _ = _assess(actor, _company(actor), _icp(actor))
    rep = _detail(actor, summary)["report"]
    assert rep["evidence_gathering"]["pages_blocked"] == 1 and rep["need_evidence"] == [] and summary["data_confidence"] == "low"
    assert any("robots.txt" in u for u in rep["unknowns"])


def test_a_thin_company_record_is_filled_from_quoted_facts_on_its_own_site(register, env):
    actor = register()
    env["pages"]["acme.example"] = _page("<p>Acme Clinics is a healthcare provider based in Lagos, Nigeria with about 120 employees.</p>")
    env["ai"] = {"company_facts": {
        "industry": {"value": "Healthcare", "quote": "Acme Clinics is a healthcare provider"},
        "country": {"value": "Nigeria", "quote": "based in Lagos, Nigeria"},
        "employee_range": {"value": "120 employees", "quote": "with about 400 employees"}}}  # this quote is not on the page
    thin = actor.post("/prospecting/companies", json={"domain": "acme.example", "name": "Acme Clinics"}).json()
    summary, _ = _assess(actor, thin, _icp(actor))
    rep = _detail(actor, summary)["report"]
    status = {c["criterion"]: (c["status"], c["source"]) for c in rep["company_fit"]["criteria"]}
    assert status["industry"] == ("match", "company website, quoted") and status["region"] == ("match", "company website, quoted")
    assert status["company size"][0] == "unknown"  # the unsupported quote was not used
    assert summary["company_fit"] == "strong" and rep["site_facts"]["country"]["quote"] == "based in Lagos, Nigeria"


def test_undated_signals_are_listed_but_not_counted(register, env):
    actor = register()
    undated = "We are expanding to a second city"
    _ai_page(env, [undated])
    env["ai"] = {"need_evidence": [NEED], "buying_signals": [{"type": "expansion", "statement": "x", "quote": undated, "url": "https://acme.example/"}]}
    summary, _ = _assess(actor, _company(actor), _icp(actor))
    rep = _detail(actor, summary)["report"]
    assert len(rep["buying_signals"]) == 1 and summary["likelihood"] == "moderate"
    assert any("carry no date" in u for u in rep["unknowns"]) and "0 credible" not in " ".join(rep["likelihood"]["drivers"])


def test_a_site_fact_whose_quote_does_not_say_it_is_not_used(register, env):
    actor = register()
    env["pages"]["acme.example"] = _page("<p>Acme Clinics is a healthcare provider.</p>")
    env["ai"] = {"company_facts": {"industry": {"value": "Healthcare", "quote": "Acme Clinics is a healthcare provider"},
                                   "country": {"value": "United States", "quote": "Acme Clinics is a healthcare provider"}}}
    thin = actor.post("/prospecting/companies", json={"domain": "acme.example", "name": "Acme Clinics"}).json()
    summary, _ = _assess(actor, thin, _icp(actor))
    rep = _detail(actor, summary)["report"]
    status = {c["criterion"]: c["status"] for c in rep["company_fit"]["criteria"]}
    assert status["industry"] == "match" and status["region"] == "unknown"
    assert rep["evidence_gathering"]["rejected_reasons"] == {"quote_does_not_say_it": 1}


def test_quote_supports_checks_what_the_quote_says():
    from app.services.website_analysis import quote_supports
    assert quote_supports("Nigeria", "based in Lagos, Nigeria")
    assert quote_supports("120 employees", "with about 120 employees")
    assert quote_supports("Project management software / SaaS", "the easiest-to-use project management software")
    assert not quote_supports("United States", "Basecamp is designed, built, and backed by 37signals")
    assert not quote_supports("", "anything") and not quote_supports("x", "")

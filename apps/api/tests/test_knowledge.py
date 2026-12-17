from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.errors import ValidationAppError
from app.services import knowledge, web_fetch
from app.services.web_fetch import FetchedPage

PAGE = "<html><head><title>Case study</title></head><body><p>We cut invoice time for a Kigali clinic by half.</p></body></html>"


def _note(actor, text="Our best customers are private clinics.", **kw):
    return actor.post("/knowledge", json={"kind": "note", "title": "Customers", "content": text, **kw})


def test_note_is_saved_listed_and_deduplicated(register):
    actor = register()
    assert _note(actor).status_code == 201
    assert _note(actor, "  our best customers are PRIVATE clinics. ").status_code == 409
    items = actor.get("/knowledge").json()
    assert len(items) == 1 and items[0]["kind"] == "note"


def test_knowledge_is_private_to_its_workspace(register):
    owner, other = register("A"), register("B")
    item = _note(owner).json()
    assert other.get("/knowledge").json() == []
    assert other.get(f"/knowledge/{item['id']}").status_code == 404
    assert other.delete(f"/knowledge/{item['id']}").status_code == 404
    assert owner.get(f"/knowledge/{item['id']}").status_code == 200


def test_item_limit_and_empty_content(register, monkeypatch):
    actor = register()
    assert _note(actor, "   ").status_code in (400, 422)
    monkeypatch.setattr(settings, "knowledge_max_items", 1)
    assert _note(actor).status_code == 201
    assert _note(actor, "A second, different note").status_code == 409


def test_url_is_fetched_through_the_robots_aware_fetcher(register, monkeypatch):
    actor = register()
    seen = []

    def fake(url):
        seen.append(url)
        return FetchedPage(url=url, final_url=url, status_code=200, content_type="text/html", text=PAGE, truncated=False)

    monkeypatch.setattr(knowledge, "fetch_page", fake)
    response = actor.post("/knowledge", json={"kind": "url", "url": "https://acme.example.com/case"})
    assert response.status_code == 201, response.text
    body = actor.get(f"/knowledge/{response.json()['id']}").json()
    assert "Kigali clinic" in body["content"] and body["source_url"] == "https://acme.example.com/case"
    assert actor.patch(f"/knowledge/{body['id']}", json={"content": "x"}).status_code in (400, 422)


def test_robots_disallow_blocks_fetch(monkeypatch):
    web_fetch._robots_cache.clear()
    monkeypatch.setattr(web_fetch, "fetch_robots_text", lambda origin: (200, "User-agent: *\nDisallow: /private\n"))
    web_fetch.ensure_robots_allows("https://robots-a.example.com/public")
    with pytest.raises(ValidationAppError) as err:
        web_fetch.ensure_robots_allows("https://robots-a.example.com/private/x")
    assert err.value.code == "robots_disallowed"


def test_robots_unreachable_is_not_assumed_allowed(monkeypatch):
    monkeypatch.setattr(web_fetch, "fetch_robots_text", lambda origin: (503, ""))
    with pytest.raises(ValidationAppError) as err:
        web_fetch.ensure_robots_allows("https://robots-b.example.com/")
    assert err.value.code == "robots_unconfirmed"


def test_missing_robots_file_allows(monkeypatch):
    monkeypatch.setattr(web_fetch, "fetch_robots_text", lambda origin: (404, ""))
    web_fetch.ensure_robots_allows("https://robots-c.example.com/anything")

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.errors import ValidationAppError
from app.db.session import session_scope
from app.main import app
from app.models.identity import UserSession
from app.services.web_fetch import fetch_page
from conftest import API, PASSWORD, alembic_config


def test_migrations_round_trip_without_drift():
    command.downgrade(alembic_config(), "base")
    command.upgrade(alembic_config(), "head")
    command.check(alembic_config())  # raises if the models and migrations differ


def test_validation_errors_never_echo_the_password(client):
    response = client.post(f"{API}/auth/register", json={"email": "nope", "password": "hunter2-secret-value"})
    assert response.status_code == 422
    assert "hunter2-secret-value" not in response.text
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]


def test_non_json_body_is_a_422_not_a_500(client):
    response = client.post(f"{API}/auth/login", content=b"\xff not json", headers={"Content-Type": "text/plain"})
    assert response.status_code == 422


def test_oversized_body_is_refused_even_without_content_length(client):
    def chunks():
        for _ in range(3):
            yield b"x" * (settings.max_request_body_bytes // 2)

    response = client.post(f"{API}/auth/login", content=chunks(), headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_security_headers_and_health(client):
    assert client.get("/health/live").status_code == 200
    ready = client.get("/health/ready")
    assert ready.status_code == 200, ready.text
    assert ready.headers["x-content-type-options"] == "nosniff"


def test_general_rate_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_per_minute", 3)
    codes = [client.get(f"{API}/auth/me").status_code for _ in range(8)]
    assert 429 in codes


def _refresh(cookie: str):
    with TestClient(app) as other:
        other.cookies.set(settings.refresh_cookie_name, cookie)
        return other.post(f"{API}/auth/refresh")


def test_concurrent_refresh_does_not_sign_the_user_out(client, register):
    register()
    cookie = client.cookies.get(settings.refresh_cookie_name)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_refresh, [cookie, cookie]))
    assert sorted(r.status_code for r in results) == [200, 401]
    loser = next(r for r in results if r.status_code == 401)
    assert loser.json()["error"]["code"] == "refresh_in_progress"
    with session_scope() as db:
        assert db.query(UserSession).filter(UserSession.revoked_at.is_(None)).count() == 1


def test_replaying_an_old_refresh_token_later_revokes_everything(client, register):
    register()
    cookie = client.cookies.get(settings.refresh_cookie_name)
    assert _refresh(cookie).status_code == 200
    with session_scope() as db:
        old = db.query(UserSession).filter(UserSession.revoked_at.is_not(None)).one()
        old.revoked_at = old.revoked_at.replace(year=old.revoked_at.year - 1)
    assert _refresh(cookie).status_code == 401
    with session_scope() as db:
        assert db.query(UserSession).filter(UserSession.revoked_at.is_(None)).count() == 0


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://169.254.169.254/latest/meta-data", "http://[::1]/", "http://10.0.0.5/",
    "http://localhost/", "https://example.com:8443/", "file:///etc/passwd", "http://user:pw@example.com/",
])
def test_fetcher_refuses_private_and_unusual_targets(url):
    with pytest.raises(ValidationAppError):
        fetch_page(url)


def test_tenants_cannot_reach_each_other(register):
    first, second = register("First"), register("Second")
    company = first.post("/prospecting/companies", json={"name": "Target Ltd", "domain": "target.example.com"}).json()
    icp = first.post("/icps", json={"name": "ICP", "content": {"summary": "s"}})
    assert icp.status_code == 201, icp.text
    workspace = first.get("/auth/me").json()["workspace"]["id"]

    assert second.get("/prospecting/companies").json() == []
    assert second.get(f"/icps/{icp.json()['id']}").status_code == 404
    assert second.get("/prospecting/companies", headers={"X-Workspace-ID": workspace}).status_code == 403
    assert second.post("/prospecting/contacts", json={"company_id": company["id"], "full_name": "X Y"}).status_code == 404


def test_viewer_is_read_only(client, register):
    owner = register()
    invite = owner.post("/members/invites", json={"email": "viewer@example.com", "role": "viewer"})
    assert invite.status_code == 201, invite.text
    token = invite.json()["invite_url"].split("token=")[1]
    accepted = client.post(f"{API}/auth/accept-invite",
                           json={"token": token, "password": PASSWORD, "full_name": "View Only"})
    assert accepted.status_code == 200, accepted.text
    headers = {"Authorization": f"Bearer {accepted.json()['access_token']}"}
    assert client.get(f"{API}/prospecting/companies", headers=headers).status_code == 200
    assert client.post(f"{API}/prospecting/companies", headers=headers, json={"name": "No"}).status_code == 403

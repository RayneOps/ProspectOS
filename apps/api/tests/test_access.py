from __future__ import annotations

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine

from conftest import API, PASSWORD


def _invite(owner, client, role, email):
    invite = owner.post("/members/invites", json={"email": email, "role": role})
    assert invite.status_code == 201, invite.text
    token = invite.json()["invite_url"].split("token=")[1]
    accepted = client.post(f"{API}/auth/accept-invite", json={"token": token, "password": PASSWORD, "full_name": "Invitee"})
    assert accepted.status_code == 200, accepted.text
    return {"Authorization": f"Bearer {accepted.json()['access_token']}"}


def _approve(email_owner_id=None):
    with engine.begin() as c:
        c.execute(text("UPDATE accounts SET beta_status = 'approved'"))


def test_new_account_waits_for_approval_but_can_use_free_features(register, monkeypatch):
    monkeypatch.setattr(settings, "beta_require_approval", True)
    actor = register()
    assert actor.get("/usage").json()["beta_status"] == "pending"
    assert actor.post("/knowledge", json={"kind": "note", "content": "ok"}).status_code == 201
    for path, body in (("/market/segments/generate", None), ("/business/analyze", {"website_url": "https://acme.example.com/"}),
                       ("/knowledge", {"kind": "url", "url": "https://acme.example.com/"})):
        response = actor.post(path, json=body) if body else actor.post(path)
        assert response.status_code == 403, (path, response.text)
        assert response.json()["error"]["code"] == "beta_approval_required"
    _approve()
    assert actor.post("/market/segments/generate").status_code in (202, 409)


def test_suspended_account_is_blocked_even_when_approval_is_not_required(register):
    actor = register()
    with engine.begin() as c:
        c.execute(text("UPDATE accounts SET beta_status = 'suspended'"))
    response = actor.post("/market/segments/generate")
    assert response.status_code == 403 and response.json()["error"]["code"] == "beta_suspended"


def test_account_and_global_caps(register, monkeypatch):
    a, b = register("A"), register("B")
    monkeypatch.setattr(settings, "quota_account_runs_per_day", 1)
    assert a.post("/market/segments/generate").status_code == 202
    over = a.post("/market/segments/generate")
    assert over.status_code == 429 and over.json()["error"]["code"] == "quota_exceeded"
    assert b.post("/market/segments/generate").status_code == 202  # another account is unaffected
    monkeypatch.setattr(settings, "quota_account_runs_per_day", 50)
    monkeypatch.setattr(settings, "quota_global_runs_per_day", 2)
    blocked = b.post("/market/segments/generate")
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "global_quota_exceeded"
    assert b.get("/usage").json()["runs_used_24h"] == 1


def test_member_only_enters_assigned_workspaces(register, client):
    owner = register()
    second = owner.post("/workspaces", json={"name": "Second"}).json()
    default = next(w for w in owner.get("/workspaces").json() if w["is_default"])
    member_headers = _invite(owner, client, "member", "member@example.com")

    visible = client.get(f"{API}/workspaces", headers=member_headers).json()
    assert [w["id"] for w in visible] == [default["id"]]  # invitation starts in the default workspace only
    denied = client.get(f"{API}/knowledge", headers={**member_headers, "X-Workspace-ID": second["id"]})
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "workspace_forbidden"

    members = owner.get("/members").json()
    user_id = next(m["user_id"] for m in members if m["email"] == "member@example.com")
    assert owner.post(f"/workspaces/{second['id']}/members", json={"user_id": user_id}).status_code == 201
    allowed = client.get(f"{API}/knowledge", headers={**member_headers, "X-Workspace-ID": second["id"]})
    assert allowed.status_code == 200
    assert owner.delete(f"/workspaces/{second['id']}/members/{user_id}").status_code == 204
    again = client.get(f"{API}/knowledge", headers={**member_headers, "X-Workspace-ID": second["id"]})
    assert again.status_code == 403


def test_member_cannot_manage_workspace_assignments(register, client):
    owner = register()
    default = owner.get("/workspaces").json()[0]
    headers = _invite(owner, client, "member", "m2@example.com")
    r = client.post(f"{API}/workspaces/{default['id']}/members", headers=headers, json={"user_id": default["id"]})
    assert r.status_code == 403


def test_cannot_assign_someone_from_another_account(register):
    a, b = register("A"), register("B")
    b_user = b.get("/auth/me").json()["user"]["id"]
    ws = a.get("/workspaces").json()[0]
    r = a.post(f"/workspaces/{ws['id']}/members", json={"user_id": b_user})
    assert r.status_code == 422 and r.json()["error"]["code"] == "not_a_member"


def test_admin_sees_every_workspace(register, client):
    owner = register()
    owner.post("/workspaces", json={"name": "Second"})
    headers = _invite(owner, client, "admin", "admin@example.com")
    assert len(client.get(f"{API}/workspaces", headers=headers).json()) == 2

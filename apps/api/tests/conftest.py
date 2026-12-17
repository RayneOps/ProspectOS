"""Focused tests against real PostgreSQL and Redis. Network and AI calls are stubbed.

    TEST_DATABASE_URL=postgresql+psycopg://user:pass@127.0.0.1:5434/prospectos_test
    TEST_REDIS_URL=redis://127.0.0.1:6380/15

The database is reset, so its name must end in `_test`.
"""
from __future__ import annotations

import os
import uuid

import pytest

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
if not DATABASE_URL.split("?")[0].endswith("_test"):
    raise pytest.UsageError("Set TEST_DATABASE_URL to a throwaway database whose name ends in _test")

# Set before the application is imported; environment variables take priority over any .env file.
os.environ.update(
    DATABASE_URL=DATABASE_URL,
    REDIS_URL=os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6380/15"),
    APP_ENV="development",
    SECRET_KEY="test-only-secret-key-that-is-long-enough-for-hs256",
    AI_EXECUTION_MODE="inline",
    RATE_LIMIT_ENABLED="false",
    BETA_REQUIRE_APPROVAL="false",  # tests of the gate switch it on explicitly
    ALLOW_PRIVATE_NETWORK_FETCH="false",
    NVIDIA_API_KEY="",
    HUNTER_API_KEY="",
    RESEND_API_KEY="",
)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"
PASSWORD = "a-long-test-password"


def alembic_config() -> Config:
    root = os.path.dirname(os.path.dirname(__file__))
    config = Config(os.path.join(root, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(root, "alembic"))
    return config


@pytest.fixture(scope="session", autouse=True)
def schema():
    command.downgrade(alembic_config(), "base")
    command.upgrade(alembic_config(), "head")


@pytest.fixture(autouse=True)
def clean_database(schema):
    yield
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


class Actor:
    def __init__(self, client: TestClient, token: str, email: str) -> None:
        self.client, self.email = client, email
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path, **kw):
        return self.client.get(API + path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def post(self, path, **kw):
        return self.client.post(API + path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def patch(self, path, **kw):
        return self.client.patch(API + path, headers=self.headers, **kw)

    def delete(self, path):
        return self.client.delete(API + path, headers=self.headers)


@pytest.fixture
def register(client):
    def _register(company: str = "Acme") -> Actor:
        email = f"{uuid.uuid4().hex[:10]}@example.com"
        response = client.post(f"{API}/auth/register", json={
            "email": email, "password": PASSWORD, "full_name": "Test Person", "company_name": company})
        assert response.status_code == 201, response.text
        return Actor(client, response.json()["access_token"], email)

    return _register

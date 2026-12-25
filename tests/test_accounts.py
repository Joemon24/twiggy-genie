"""Backend account behavior and data isolation; no persistent test tokens are printed."""

import secrets
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from mcp import Client
from sqlalchemy import func, select

from tests.test_stage2 import BearerAuth
from twiggy_genie.accounts import token_digest
from twiggy_genie.app import create_app
from twiggy_genie.config import Settings
from twiggy_genie.database import Database
from twiggy_genie.models import AccessSession, Profile, User

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
ORIGIN = "https://testserver"


@pytest.fixture
def account_app(tmp_path):
    database = Database(f"sqlite:///{tmp_path / 'accounts.db'}", testing=True)
    database.create_schema()
    app = create_app(Settings(public_base_url=ORIGIN), database)
    with TestClient(app, base_url=ORIGIN) as client:
        yield client, database
    database.dispose()


def mint(client, **overrides):
    response = client.post("/api/eval/token", json={**PROFILE, **overrides})
    assert response.status_code == 200
    token = response.json()["token"]
    return token, {"Authorization": f"Bearer {token}"}


def test_eval_tokens_create_distinct_persistent_users_and_only_hashes(account_app):
    client, database = account_app
    a, headers_a = mint(client)
    b, headers_b = mint(client)
    assert a != b
    profile_a = client.get("/api/profile", headers=headers_a).json()
    profile_b = client.get("/api/profile", headers=headers_b).json()
    assert profile_a["user_id"] != profile_b["user_id"]
    assert profile_a["budget_paise"] == 50000
    assert profile_a["synthetic_address"] is True
    assert profile_a["allergens"] == ["peanut"]
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2
        stored = list(session.scalars(select(AccessSession)))
        assert {row.token_sha256 for row in stored} == {token_digest(a), token_digest(b)}
        assert all(row.password_hash is None for row in session.scalars(select(User)))
    print("Eval success: two requests created two isolated users; stored token hashes only.")


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_eval_accepts_all_contract_diets(account_app, diet):
    client, _ = account_app
    _, headers = mint(client, diet=diet)
    assert client.get("/api/profile", headers=headers).json()["diet"] == diet


@pytest.mark.parametrize("change", [
    {"diet": "vegan"}, {"city": "unknown"}, {"allergens": ["unknown"]},
    {"budget": -1}, {"budget": "NaN"}, {"budget": "1.001"},
    {"address": "Partial address"}, {"lat": 91, "lng": 77, "address": "Address"},
    {"user_id": "someone-else"},
])
def test_invalid_eval_inputs_create_no_users(account_app, change):
    client, database = account_app
    response = client.post("/api/eval/token", json={**PROFILE, **change})
    assert response.status_code == 422
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 0


def test_database_token_can_call_mcp_and_revoke_or_expire(account_app):
    client, database = account_app
    token, headers = mint(client)
    headers.update({"Accept": "application/json, text/event-stream",
                    "MCP-Protocol-Version": "2025-11-25"})
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "whoami", "arguments": {}}}
    result = client.post("/mcp", headers=headers, json=call)
    assert result.status_code == 200
    returned = result.json()["result"]["structuredContent"]["user_id"]
    with database.transaction() as session:
        record = session.get(AccessSession, token_digest(token))
        assert returned == record.user_id
        record.revoked = True
    assert client.post("/mcp", headers=headers, json=call).status_code == 401
    with database.transaction() as session:
        record = session.get(AccessSession, token_digest(token))
        record.revoked = False
        record.expires_at = int(time.time()) - 1
    assert client.post("/mcp", headers=headers, json=call).status_code == 401
    print("Auth failure path: revoked and expired database tokens both returned HTTP 401.")


def test_signup_login_cookie_flags_and_logout(account_app):
    client, database = account_app
    password = secrets.token_urlsafe(24)
    body = {"email": "demo@example.test", "password": password, "profile": PROFILE}
    signup = client.post("/api/auth/signup", json=body)
    assert signup.status_code == 201
    cookie = signup.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert password not in signup.text
    with database.session() as session:
        user = session.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != password
        assert user.is_eval is False
    assert client.post("/api/auth/signup", json=body).status_code == 409
    wrong = client.post("/api/auth/login", json={"email": body["email"],
                                               "password": secrets.token_urlsafe(24)})
    assert wrong.status_code == 401
    assert client.post("/api/auth/login", json={"email": body["email"],
                                              "password": password}).status_code == 200
    assert client.get("/api/profile").status_code == 200
    assert client.post("/api/auth/logout").status_code == 403  # Cookie mutation needs Origin.
    assert client.post("/api/auth/logout", headers={"Origin": ORIGIN}).status_code == 204
    assert client.get("/api/profile").status_code == 401


def test_profile_changes_are_owned_and_reject_cross_origin_cookie_mutation(account_app):
    client, database = account_app
    _, a = mint(client)
    _, b = mint(client)
    original_b = client.get("/api/profile", headers=b).json()
    changed = client.put("/api/profile", headers=a, json={**PROFILE, "diet": "jain"})
    assert changed.status_code == 200
    assert changed.json()["version"] == 2
    assert client.get("/api/profile", headers=b).json() == original_b
    assert client.get("/api/profile", headers=a,
                      params={"user_id": original_b["user_id"]}).json()["diet"] == "jain"
    assert client.put("/api/profile", headers=a,
                      json={**PROFILE, "user_id": original_b["user_id"]}).status_code == 422
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(Profile)) == 2


def test_validation_does_not_reflect_password_or_database_errors(account_app):
    client, database = account_app
    bad = secrets.token_urlsafe(5)
    response = client.post("/api/auth/login", json={"email": "bad", "password": bad})
    assert response.status_code == 422 and bad not in response.text
    assert client.post("/api/eval/token", headers={"Origin": "https://attacker.example"},
                       json=PROFILE).status_code == 403


def test_health_never_opens_a_database_connection(monkeypatch):
    app = create_app(Settings(database_url="postgresql://127.0.0.1:1/unused"))

    def forbidden(*args, **kwargs):
        raise AssertionError("Health queried the database")

    monkeypatch.setattr(app.state.database.engine, "connect", forbidden)
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"


def test_no_database_means_health_works_and_eval_is_unavailable():
    with TestClient(create_app(Settings())) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/api/eval/token", json=PROFILE).status_code == 503


async def test_eval_token_round_trip_over_real_http_and_official_mcp_client(server):
    base, _ = server
    async with httpx.AsyncClient() as http:
        response = await http.post(f"{base}/api/eval/token", json=PROFILE)
        assert response.status_code == 200
        token = response.json()["token"]
        profile = await http.get(f"{base}/api/profile",
                                 headers={"Authorization": f"Bearer {token}"})
    async with Client(f"{base}/mcp", auth=BearerAuth(token)) as client:
        await client.list_tools()
        result = await client.call_tool("whoami", {})
    assert result.structured_content["user_id"] == profile.json()["user_id"]
    print("Real HTTP success: eval token -> persistent profile -> official MCP identity match.")


def test_cookie_profile_update_rejects_foreign_origin(account_app):
    client, _ = account_app
    body = {"email": "csrf@example.test", "password": secrets.token_urlsafe(24),
            "profile": PROFILE}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    before = client.get("/api/profile").json()
    changed = client.put("/api/profile", headers={"Origin": "https://attacker.example"},
                         json={**PROFILE, "diet": "jain"})
    assert changed.status_code == 403
    assert client.get("/api/profile").json() == before


def test_session_persists_across_application_recreation(account_app):
    client, database = account_app
    _, headers = mint(client)
    expected = client.get("/api/profile", headers=headers).json()
    with TestClient(create_app(Settings(public_base_url=ORIGIN), database),
                    base_url=ORIGIN) as another_app:
        assert another_app.get("/api/profile", headers=headers).json() == expected


def test_old_bootstrap_configuration_never_grants_access(monkeypatch):
    import hashlib
    import json

    token = secrets.token_urlsafe(32)
    monkeypatch.setenv("MCP_BOOTSTRAP_CREDENTIALS", json.dumps([{
        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
        "user_id": "obsolete", "expires_at": int(time.time()) + 3600,
    }]))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("PUBLIC_BASE_URL", ORIGIN)
    with TestClient(create_app(), base_url=ORIGIN) as client:
        response = client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream",
        }, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert response.status_code == 401

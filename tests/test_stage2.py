"""Stage 2 contract probes over a real local HTTP server, with disposable identities."""

import asyncio
import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx
import httpx2
import pytest
from mcp import Client
from pydantic import ValidationError

from twiggy_genie.config import BootstrapCredential, Settings


class BearerAuth(httpx2.Auth):
    def __init__(self, token: str):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = f"Bearer {self.token}"
        yield request


def test_health_is_public_uncached_and_needs_no_database_or_model(server):
    base, _ = server
    response = httpx.get(f"{base}/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["CDN-Cache-Control"] == "no-store"


@pytest.mark.parametrize("credential", ["missing", "invalid", "expired"])
@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_mcp_rejects_bad_credentials(server, credential, method):
    base, tokens = server
    headers = {"Accept": "application/json, text/event-stream"}
    if credential != "missing":
        headers["Authorization"] = f"Bearer {tokens.get(credential, secrets.token_urlsafe(32))}"
    response = httpx.request(method, f"{base}/mcp", headers=headers, follow_redirects=False)
    assert response.status_code == 401
    assert "Bearer" in response.headers["www-authenticate"]
    assert "user_id" not in response.text


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_real_sdk_lists_schema_and_calls_exact_mcp_path(server, mode):
    base, tokens = server
    async with Client(f"{base}/mcp", auth=BearerAuth(tokens["alice"]), mode=mode) as client:
        listing = await client.list_tools()
        assert [tool.name for tool in listing.tools] == ["whoami"]
        tool = listing.tools[0]
        assert tool.input_schema["properties"] == {}
        assert tool.output_schema["properties"]["user_id"]["type"] == "string"
        result = await client.call_tool("whoami", {})
        assert not result.is_error
        assert result.structured_content == {"user_id": "alice"}
        assert tokens["alice"] not in result.model_dump_json()


async def test_concurrent_callers_have_separate_identity(server):
    base, tokens = server

    async def call(user):
        async with Client(f"{base}/mcp", auth=BearerAuth(tokens[user])) as client:
            await client.list_tools()
            result = await client.call_tool("whoami", {})
            return result.structured_content

    users = ["alice", "bob"] * 5
    results = await asyncio.gather(*(call(user) for user in users))
    assert results == [{"user_id": user} for user in users]


async def test_tool_arguments_cannot_change_authenticated_identity(server):
    base, tokens = server
    async with Client(f"{base}/mcp", auth=BearerAuth(tokens["alice"])) as client:
        await client.list_tools()
        result = await client.call_tool("whoami", {"user_id": "bob"})
        # Either schema rejection or the authenticated identity is safe; never trust the argument.
        assert result.is_error or result.structured_content == {"user_id": "alice"}


@pytest.mark.parametrize(
    ("header", "value", "status"),
    [("Host", "attacker.example", 421), ("Origin", "https://attacker.example", 403)],
)
def test_untrusted_host_and_origin_are_refused(server, header, value, status):
    base, tokens = server
    response = httpx.post(
        f"{base}/mcp",
        headers={
            "Authorization": f"Bearer {tokens['alice']}",
            "Accept": "application/json, text/event-stream",
            header: value,
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert response.status_code == status


def test_no_redirect_on_mcp(server):
    base, tokens = server
    response = httpx.post(
        f"{base}/mcp",
        headers={
            "Authorization": f"Bearer {tokens['alice']}",
            "Accept": "application/json, text/event-stream",
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "stage2-probe", "version": "1"},
        }},
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert "location" not in response.headers


def test_empty_config_denies_access():
    from twiggy_genie.auth import BootstrapTokenVerifier

    verifier = BootstrapTokenVerifier(Settings())
    assert asyncio.run(verifier.verify_token(secrets.token_urlsafe(32))) is None


@pytest.mark.parametrize("url", [
    "http://public.example", "https://public.example/path", "https://a:b@public.example",
    "https://public.example?token=bad", "https://public.example#fragment",
])
def test_invalid_public_origins_fail_configuration(url):
    with pytest.raises(ValidationError):
        Settings(public_base_url=url)


def test_duplicate_credentials_cannot_identify_two_users():
    entry = BootstrapCredential(token_sha256="a" * 64, user_id="alice", expires_at=1)
    with pytest.raises(ValidationError):
        Settings(bootstrap_credentials=[entry, entry.model_copy(update={"user_id": "bob"})])


def test_token_generator_keeps_credentials_off_stdout_and_protects_files(tmp_path):
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "scripts/create_test_token.py")],
        cwd=tmp_path,
        env={"PYTHONPATH": str(root), "PATH": os.environ.get("PATH", "")},
        check=True, capture_output=True, text=True,
    )
    folder = tmp_path / ".inspector"
    token = (folder / "token.txt").read_text().strip()
    assert token not in result.stdout + result.stderr
    assert folder.stat().st_mode & 0o777 == 0o700
    for path in folder.iterdir():
        assert path.stat().st_mode & 0o777 == 0o600
    entry = json.loads((folder / "bootstrap.json").read_text())[0]
    assert entry["token_sha256"] == hashlib.sha256(token.encode()).hexdigest()
    assert 3500 < entry["expires_at"] - time.time() <= 3600

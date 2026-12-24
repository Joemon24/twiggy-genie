"""The actual pinned MCP Inspector CLI, not a substitute JSON-RPC implementation."""

import json
import os
import secrets
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize("era", ["modern", "legacy"])
def test_inspector_lists_and_calls_tool(server, tmp_path, era):
    base, tokens = server
    root = Path(__file__).resolve().parents[1]
    local_bun = root / ".tools/bun/bin/bun"
    bun = os.environ.get("BUN_EXECUTABLE") or shutil.which("bun")
    if not bun and local_bun.is_file():
        bun = str(local_bun)
    assert bun, "Install Bun 1.5.0 or set BUN_EXECUTABLE before running Inspector tests"
    cli = root / "node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js"
    client_config = tmp_path / "client-settings.json"
    client_config.write_text("{}")
    config = tmp_path / "mcp.json"

    def run(method, token, *extra):
        config.write_text(json.dumps({"mcpServers": {"twiggy": {
            "type": "streamable-http", "url": f"{base}/mcp",
            "headers": {"Authorization": f"Bearer {token}"},
        }}}))
        config.chmod(0o600)
        return subprocess.run(
            [bun, "--bun", str(cli), "--cli", "--config", str(config), "--server", "twiggy",
             "--client-config", str(client_config), "--stored-auth-only", "--protocol-era", era,
             "--format", "json", "--quiet", "--method", method, *extra],
            cwd=root, env={
                "PATH": os.environ.get("PATH", ""),
                "MCP_INSPECTOR_OAUTH_STATE_PATH": str(tmp_path / "oauth.json"),
            },
            capture_output=True, text=True, timeout=25,
        )

    listing = run("tools/list", tokens["alice"])
    assert listing.returncode == 0, listing.stderr
    body = json.loads(listing.stdout)
    result = body.get("result", body)
    assert [tool["name"] for tool in result["tools"]] == ["whoami"]
    response = run("tools/call", tokens["alice"], "--tool-name", "whoami")
    assert response.returncode == 0, response.stderr
    body = json.loads(response.stdout)
    result = body.get("result", body)
    assert result["structuredContent"] == {"user_id": "alice"}
    assert not result.get("isError", False)
    for token in tokens.values():
        assert token not in response.stdout + response.stderr + listing.stdout + listing.stderr
    print(f"Inspector {era} tools/list: whoami; tools/call: {result['structuredContent']}")

    rejected = run("tools/call", secrets.token_urlsafe(32), "--tool-name", "whoami")
    assert rejected.returncode != 0
    assert "alice" not in rejected.stdout + rejected.stderr
    assert "401" in rejected.stderr or "auth" in rejected.stderr.lower()
    print(f"Inspector {era} invalid token: refused (exit {rejected.returncode})")

"""Disposable real-HTTP server shared by SDK and Inspector contract probes."""

import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import time

import httpx
import pytest


@pytest.fixture(scope="session")
def server():
    tokens = {user: secrets.token_urlsafe(32) for user in ["alice", "bob", "expired"]}
    now = int(time.time())
    credentials = [
        {
            "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
            "user_id": user,
            "expires_at": now - 1 if user == "expired" else now + 3600,
        }
        for user, token in tokens.items()
    ]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "twiggy_genie.app:create_app", "--factory",
             "--fd", str(listener.fileno()), "--log-level", "warning"],
            pass_fds=(listener.fileno(),),
            env={
                "PATH": os.environ.get("PATH", ""),
                "PUBLIC_BASE_URL": base,
                "MCP_BOOTSTRAP_CREDENTIALS": json.dumps(credentials),
            },
        )
        try:
            for _ in range(100):
                if process.poll() is not None:
                    pytest.fail("Test server exited during startup")
                try:
                    if httpx.get(f"{base}/health", timeout=0.2).status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.05)
            else:
                pytest.fail("Test server did not start")
            yield base, tokens
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

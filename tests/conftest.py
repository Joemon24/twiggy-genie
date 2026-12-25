"""Disposable real-HTTP server shared by SDK and Inspector contract probes."""

import os
import secrets
import socket
import subprocess
import sys
import time

import httpx
import pytest

from twiggy_genie.accounts import token_digest
from twiggy_genie.database import Database
from twiggy_genie.models import AccessSession, User


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    tokens = {user: secrets.token_urlsafe(32) for user in ["alice", "bob", "expired"]}
    now = int(time.time())
    database_url = f"sqlite:///{tmp_path_factory.mktemp('server') / 'accounts.db'}"
    database = Database(database_url, testing=True)
    database.create_schema()
    with database.transaction() as session:
        session.add_all(User(id=user, is_eval=True) for user in tokens)
        session.flush()
        session.add_all(AccessSession(
            token_sha256=token_digest(token), user_id=user,
            expires_at=now - 1 if user == "expired" else now + 3600,
        ) for user, token in tokens.items())
    database.dispose()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tests.server_app:create_test_app", "--factory",
             "--fd", str(listener.fileno()), "--log-level", "warning"],
            pass_fds=(listener.fileno(),),
            env={
                "PATH": os.environ.get("PATH", ""),
                "PUBLIC_BASE_URL": base,
                "TWIGGY_TEST_DATABASE_URL": database_url,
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

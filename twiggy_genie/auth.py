"""MCP bearer verification against the same persistent sessions used by the browser."""

import anyio
from mcp.server.auth.provider import AccessToken
from sqlalchemy.exc import SQLAlchemyError

from twiggy_genie.accounts import resolve_session
from twiggy_genie.config import Settings
from twiggy_genie.database import Database


class DatabaseTokenVerifier:
    def __init__(self, settings: Settings, database: Database | None):
        self.settings = settings
        self.database = database

    async def verify_token(self, token: str) -> AccessToken | None:
        if self.database is None or not 32 <= len(token) <= 256:
            return None
        try:
            record = await anyio.to_thread.run_sync(resolve_session, self.database, token)
        except SQLAlchemyError:
            # Fail closed without logging a connection string or exposing DB errors to clients.
            return None
        if record is None:
            return None
        return AccessToken(
            token=token, client_id="twiggy", subject=record.user_id,
            scopes=["commerce"], expires_at=record.expires_at,
            resource=self.settings.mcp_url, claims={"iss": self.settings.public_base_url},
        )

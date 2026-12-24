"""Expiring hashed credentials for Stage 2 only; persistent sessions arrive in Stage 3."""

import hashlib
import secrets
import time

from mcp.server.auth.provider import AccessToken

from twiggy_genie.config import Settings


class BootstrapTokenVerifier:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def verify_token(self, token: str) -> AccessToken | None:
        if not 32 <= len(token) <= 256:
            return None
        digest = hashlib.sha256(token.encode()).hexdigest()
        for entry in self.settings.bootstrap_credentials:
            if (
                secrets.compare_digest(digest, entry.token_sha256)
                and entry.expires_at > time.time()
            ):
                return AccessToken(
                    token=token,
                    client_id="twiggy-bootstrap",
                    subject=entry.user_id,
                    scopes=["identity:read"],
                    expires_at=entry.expires_at,
                    resource=self.settings.mcp_url,
                    claims={"iss": self.settings.public_base_url},
                )
        return None

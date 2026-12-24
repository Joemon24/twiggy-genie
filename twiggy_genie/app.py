"""FastAPI host and official MCP Streamable HTTP transport."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Response
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl, BaseModel, ConfigDict

from twiggy_genie.auth import BootstrapTokenVerifier
from twiggy_genie.config import Settings


class IdentityResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    mcp = MCPServer(
        "Twiggy Genie",
        version="0.1.0",
        token_verifier=BootstrapTokenVerifier(settings),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(settings.public_base_url),
            resource_server_url=AnyHttpUrl(settings.mcp_url),
            required_scopes=["identity:read"],
            validate_token_resource=True,
        ),
    )

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
    def whoami() -> IdentityResult:
        """Return the authenticated synthetic user ID. No commerce action is performed."""
        token = get_access_token()
        if token is None or token.subject is None:
            raise ValueError("Authentication required")
        return IdentityResult(user_id=token.subject)

    host = urlsplit(settings.public_base_url).netloc
    transport = mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        max_request_body_size=64 * 1024,
        transport_security=TransportSecuritySettings(
            allowed_hosts=[host],
            allowed_origins=[settings.public_base_url],
        ),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="Twiggy Genie", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    def health(response: Response) -> dict[str, str]:
        response.headers["Cache-Control"] = "no-store"
        response.headers["CDN-Cache-Control"] = "no-store"
        return {"status": "ok"}

    # Exact /mcp route is owned by the SDK; mounting here avoids /mcp -> /mcp/ redirects.
    # FastAPI dependencies do not protect mounted apps: auth lives in MCPServer above.
    app.mount("/", transport)
    return app

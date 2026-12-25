"""FastAPI host and official MCP Streamable HTTP transport."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl, BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from twiggy_genie.api import account_router
from twiggy_genie.auth import DatabaseTokenVerifier
from twiggy_genie.config import Settings
from twiggy_genie.database import Database


class IdentityResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str


def create_app(settings: Settings | None = None, database: Database | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    owned_database = database is None
    if database is None and settings.database_url is not None:
        database = Database(settings.database_url.get_secret_value())
    mcp = MCPServer(
        "Twiggy Genie",
        version="0.1.0",
        token_verifier=DatabaseTokenVerifier(settings, database),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(settings.public_base_url),
            resource_server_url=AnyHttpUrl(settings.mcp_url),
            required_scopes=["commerce"],
            validate_token_resource=True,
        ),
    )

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
    def whoami() -> IdentityResult:
        """Return the authenticated database user ID. No commerce action is performed."""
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
        try:
            async with mcp.session_manager.run():
                yield
        finally:
            if owned_database and database is not None:
                database.dispose()

    app = FastAPI(title="Twiggy Genie", version="0.1.0", lifespan=lifespan)
    app.state.database = database

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        return JSONResponse(
            status_code=503, content={"detail": "Database temporarily unavailable; retry shortly"},
            headers={"Cache-Control": "no-store", "Retry-After": "5"},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # FastAPI's default error embeds input values, potentially including passwords/tokens.
        errors = [{"location": list(error["loc"]), "type": error["type"]} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.get("/health")
    def health(response: Response) -> dict[str, str]:
        response.headers["Cache-Control"] = "no-store"
        response.headers["CDN-Cache-Control"] = "no-store"
        return {"status": "ok"}

    app.include_router(account_router(settings, database))

    # Exact /mcp route is owned by the SDK; mounting here avoids /mcp -> /mcp/ redirects.
    # FastAPI dependencies do not protect mounted apps: auth lives in MCPServer above.
    app.mount("/", transport)
    return app

"""Explicit deployment configuration; never loads personal or .env files implicitly."""

import os
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_base_url: str = "http://127.0.0.1:8000"
    database_url: SecretStr | None = None
    session_ttl_seconds: int = Field(default=86400, ge=60, le=604800)

    @model_validator(mode="after")
    def validate_configuration(self) -> Self:
        url = urlsplit(self.public_base_url)
        local = url.hostname in {"localhost", "127.0.0.1", "::1"}
        if (
            not url.hostname
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
            or url.path not in {"", "/"}
            or url.scheme not in ({"http", "https"} if local else {"https"})
        ):
            raise ValueError("PUBLIC_BASE_URL must be an HTTPS origin (HTTP allowed for loopback)")
        self.public_base_url = self.public_base_url.rstrip("/")
        return self

    @property
    def mcp_url(self) -> str:
        return f"{self.public_base_url}/mcp"

    @classmethod
    def from_env(cls) -> Self:
        return cls(
            public_base_url=os.environ.get("PUBLIC_BASE_URL")
            or os.environ.get("RENDER_EXTERNAL_URL")
            or "http://127.0.0.1:8000",
            database_url=os.environ.get("DATABASE_URL") or None,
        )

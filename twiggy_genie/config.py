"""Explicit deployment configuration; never loads personal or .env files implicitly."""

import os
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator


class BootstrapCredential(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    token_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    user_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    expires_at: int = Field(gt=0)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_base_url: str = "http://127.0.0.1:8000"
    bootstrap_credentials: list[BootstrapCredential] = Field(default_factory=list)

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
        hashes = [entry.token_sha256 for entry in self.bootstrap_credentials]
        if len(hashes) != len(set(hashes)):
            raise ValueError("Each bootstrap token must identify exactly one user")
        return self

    @property
    def mcp_url(self) -> str:
        return f"{self.public_base_url}/mcp"

    @classmethod
    def from_env(cls) -> Self:
        credentials = TypeAdapter(list[BootstrapCredential]).validate_json(
            os.environ.get("MCP_BOOTSTRAP_CREDENTIALS", "[]")
        )
        return cls(
            public_base_url=os.environ.get("PUBLIC_BASE_URL")
            or os.environ.get("RENDER_EXTERNAL_URL")
            or "http://127.0.0.1:8000",
            bootstrap_credentials=credentials,
        )

"""LuwyHub Core HTTP client configuration."""

from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


class CoreConfig(BaseModel):
    """Configuration for LuwyHub Core connection."""

    core_url: str = Field(
        default="http://127.0.0.1:30223",
        description="Base URL of LuwyHub Core API",
    )
    integration_id: str = Field(
        min_length=1,
        description="Integration ID for authentication",
    )
    api_token: str = Field(
        min_length=1,
        description="Integration API token",
    )
    provider: str = Field(
        min_length=1,
        description="Identity provider name (e.g., 'whatsapp', 'telegram')",
    )
    ed25519_private_key: str = Field(
        min_length=1,
        description="Ed25519 private key for signing assertions (PEM format)",
    )
    http_timeout: int = Field(
        default=30,
        gt=0,
        description="HTTP request timeout in seconds",
    )

    @field_validator("core_url")
    @classmethod
    def validate_core_url(cls, value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("core_url must be a valid http or https URL")
        return value.strip().rstrip("/")

    def __repr__(self) -> str:
        """Redact sensitive fields in repr."""
        return (
            f"CoreConfig(core_url={self.core_url!r}, "
            f"integration_id={self.integration_id!r}, "
            f"provider={self.provider!r}, "
            f"http_timeout={self.http_timeout})"
        )

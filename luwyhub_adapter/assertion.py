"""Ed25519 Identity Assertion builder."""

import logging
import secrets
from datetime import UTC, datetime

import jwt
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)


class IdentityAssertionPayload(BaseModel):
    """Payload untuk Signed Identity Assertion."""

    iss: str = Field(description="Issuer")
    aud: str = Field(description="Audience")
    sub: str = Field(description="Subject - external user ID")
    provider: str = Field(description="Provider")
    integration_id: str = Field(description="Integration ID")
    iat: int = Field(description="Issued at - Unix timestamp")
    exp: int = Field(description="Expiration - Unix timestamp")
    jti: str = Field(description="JWT ID - unique identifier")

    @field_validator("sub")
    @classmethod
    def sub_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Subject cannot be empty")
        return v

    @field_validator("jti")
    @classmethod
    def jti_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("JTI cannot be empty")
        return v


class IdentityAssertionBuilder:
    """Builder untuk membuat dan sign identity assertion."""

    ISSUER = "luwyhub-adapter"
    AUDIENCE = "luwyhub-core"
    ALGORITHM = "EdDSA"
    MAX_LIFETIME_SECONDS = 60

    def __init__(
        self,
        private_key_pem: str,
        integration_id: str,
    ):
        """Initialize builder dengan private key.

        Args:
            private_key_pem: Ed25519 private key dalam format PEM (PKCS8)
            integration_id: Integration ID yang dikonfigurasi
        """
        self.private_key_pem = private_key_pem
        self.integration_id = integration_id

    def build_assertion(
        self,
        provider: str,
        external_id: str,
        lifetime_seconds: int = 60,
    ) -> str:
        """Build dan sign identity assertion.

        Args:
            provider: Identity provider (whatsapp, telegram, etc)
            external_id: External user ID dari platform
            lifetime_seconds: Masa berlaku dalam detik (max 60)

        Returns:
            Signed JWT token (string)

        Raises:
            ValueError: Input tidak valid
        """
        if lifetime_seconds > self.MAX_LIFETIME_SECONDS:
            raise ValueError(f"Lifetime exceeds maximum ({self.MAX_LIFETIME_SECONDS}s)")
        if lifetime_seconds <= 0:
            raise ValueError("Lifetime must be positive")

        if not provider or not provider.strip():
            raise ValueError("Provider cannot be empty")
        if not external_id or not external_id.strip():
            raise ValueError("External ID cannot be empty")

        now_utc = datetime.now(UTC)
        iat = int(now_utc.timestamp())
        exp = iat + lifetime_seconds

        jti = self._generate_jti()

        payload = IdentityAssertionPayload(
            iss=self.ISSUER,
            aud=self.AUDIENCE,
            sub=external_id,
            provider=provider,
            integration_id=self.integration_id,
            iat=iat,
            exp=exp,
            jti=jti,
        )

        try:
            token = jwt.encode(
                payload.model_dump(),
                self.private_key_pem,
                algorithm=self.ALGORITHM,
            )
            logger.debug(
                f"Built assertion for provider={provider}, "
                f"integration={self.integration_id}"
            )
            return token
        except Exception as e:
            logger.error(f"Failed to sign assertion: {type(e).__name__}")
            raise

    def _generate_jti(self) -> str:
        """Generate unique JWT ID menggunakan cryptographic random."""
        random_bytes = secrets.token_bytes(16)
        return random_bytes.hex()

    def __repr__(self) -> str:
        """Redact private key dalam repr."""
        return (
            f"IdentityAssertionBuilder("
            f"integration_id={self.integration_id!r}, "
            f"algorithm={self.ALGORITHM})"
        )

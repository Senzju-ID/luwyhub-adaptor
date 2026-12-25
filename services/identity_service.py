"""Identity resolution service."""

import logging

from pydantic import BaseModel, Field

try:
    from ..config import CoreConfig
except ImportError:
    from config import CoreConfig
from .assertion_service import IdentityAssertionBuilder
from .core_client import CoreClient
from .errors import CoreClientError

logger = logging.getLogger(__name__)


class ResolvedIdentity(BaseModel):
    """Resolved identity dari Core."""

    user_id: str = Field(description="Internal user ID")
    is_new: bool = Field(description="Whether identity was newly created")


class IdentityResolutionService:
    """Service untuk resolusi identitas eksternal ke internal user_id."""

    def __init__(
        self,
        client: CoreClient,
        assertion_builder: IdentityAssertionBuilder,
        config: CoreConfig,
    ):
        """Initialize service.

        Args:
            client: CoreClient untuk HTTP communication
            assertion_builder: IdentityAssertionBuilder untuk JWT signing
            config: CoreConfig dengan integration_id dan provider
        """
        self.client = client
        self.assertion_builder = assertion_builder
        self.config = config

    async def resolve(
        self,
        provider: str,
        external_id: str,
        display_name: str | None = None,
    ) -> ResolvedIdentity:
        """Resolve external identity to internal user_id.

        Args:
            provider: Identity provider (whatsapp, telegram, etc)
            external_id: External user ID dari platform (trusted source required)
            display_name: Optional user display name

        Returns:
            ResolvedIdentity dengan user_id dan is_new flag

        Raises:
            ValueError: Input tidak valid
            CoreClientError: Kesalahan dari Core
        """
        if not provider or not provider.strip():
            raise ValueError("Provider cannot be empty")
        if not external_id or not external_id.strip():
            raise ValueError("External ID cannot be empty")

        # Build assertion
        try:
            assertion = self.assertion_builder.build_assertion(
                provider=provider,
                external_id=external_id,
                lifetime_seconds=60,
            )
        except Exception as e:
            logger.error(f"Failed to build assertion: {type(e).__name__}")
            raise

        # Call Core API
        try:
            response = await self.client.resolve_identity(
                provider=provider,
                external_id=external_id,
                display_name=display_name,
                assertion=assertion,
            )
        except CoreClientError as e:
            logger.warning(
                f"Identity resolution failed: code={e.code}, provider={provider}"
            )
            raise

        # Validate response
        if not isinstance(response, dict):
            logger.error(f"Invalid response type: {type(response)}")
            raise ValueError("Invalid response from Core")

        user_id = response.get("user_id")
        is_new = response.get("is_new")

        if not user_id or not isinstance(user_id, str):
            logger.error("Missing or invalid user_id in response")
            raise ValueError("Invalid user_id in response")

        if not isinstance(is_new, bool):
            logger.error("Missing or invalid is_new in response")
            raise ValueError("Invalid is_new in response")

        logger.info(
            f"Identity resolved: provider={provider}, is_new={is_new}, "
            f"integration={self.config.integration_id}"
        )

        return ResolvedIdentity(user_id=user_id, is_new=is_new)

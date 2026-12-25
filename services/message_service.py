"""Message operations service."""

import logging
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from .core_client import CoreClient
from .errors import CoreClientError
from .identity_service import IdentityResolutionService

logger = logging.getLogger(__name__)


class Message(BaseModel):
    """Message model dari Core."""

    id: str = Field(description="Message ID")
    sender_id: str = Field(description="Sender user ID")
    recipient_id: str = Field(description="Recipient user ID")
    content: str = Field(description="Message content")
    created_at: datetime = Field(description="Created timestamp")
    read_at: datetime | None = Field(default=None, description="Read timestamp")


class SendMessageRequest(BaseModel):
    """Request untuk mengirim pesan."""

    recipient_id: str = Field(description="Recipient user ID (Core internal)")
    content: str = Field(min_length=1, description="Message content")


class MessageService:
    """Service untuk operasi pesan."""

    def __init__(
        self,
        client: CoreClient,
        identity_service: IdentityResolutionService,
    ):
        """Initialize service.

        Args:
            client: CoreClient untuk HTTP communication
            identity_service: IdentityResolutionService untuk sender resolution
        """
        self.client = client
        self.identity_service = identity_service

    async def send_message(
        self,
        provider: str,
        external_id: str,
        recipient_id: str,
        content: str,
        display_name: str | None = None,
        idempotency_key: str | None = None,
    ) -> Message:
        """Send message dari trusted identity ke recipient.

        Args:
            provider: Identity provider (whatsapp, telegram)
            external_id: External user ID (trusted source required)
            recipient_id: Core internal recipient user ID
            content: Message content
            display_name: Optional sender display name
            idempotency_key: Optional caller-supplied key to preserve across retries

        Returns:
            Sent Message

        Raises:
            ValueError: Input validation error
            CoreClientError: Core error
        """
        if not recipient_id or not recipient_id.strip():
            raise ValueError("Recipient ID cannot be empty")
        if not content or not content.strip():
            raise ValueError("Content cannot be empty")

        # Resolve sender identity
        await self.identity_service.resolve(
            provider=provider,
            external_id=external_id,
            display_name=display_name,
        )

        # Preserve caller-supplied key across retries; otherwise generate fresh UUID
        key = (
            idempotency_key.strip()
            if idempotency_key and idempotency_key.strip()
            else self._generate_idempotency_key()
        )

        # Create assertion
        assertion = self.identity_service.assertion_builder.build_assertion(
            provider=provider,
            external_id=external_id,
            lifetime_seconds=60,
        )

        # Send message via Core
        try:
            response = await self.client.send_message(
                recipient_id=recipient_id,
                content=content,
                assertion=assertion,
                idempotency_key=key,
            )
        except CoreClientError as e:
            logger.warning(f"Send message failed: code={e.code}")
            raise

        return self._parse_message_response(response)

    async def get_message(
        self,
        provider: str,
        external_id: str,
        message_id: str,
        display_name: str | None = None,
    ) -> Message:
        """Get message detail untuk trusted user.

        Args:
            provider: Identity provider
            external_id: External user ID (trusted source)
            message_id: Message ID
            display_name: Optional display name

        Returns:
            Message object

        Raises:
            CoreClientError: Core error
        """
        if not message_id or not message_id.strip():
            raise ValueError("Message ID cannot be empty")

        await self.identity_service.resolve(
            provider=provider,
            external_id=external_id,
            display_name=display_name,
        )

        assertion = self.identity_service.assertion_builder.build_assertion(
            provider=provider,
            external_id=external_id,
            lifetime_seconds=60,
        )

        try:
            response = await self.client.get_message(
                message_id=message_id,
                assertion=assertion,
            )
        except CoreClientError as e:
            logger.warning(f"Get message failed: code={e.code}")
            raise

        return self._parse_message_response(response)

    async def mark_message_read(
        self,
        provider: str,
        external_id: str,
        message_id: str,
        display_name: str | None = None,
    ) -> Message:
        """Mark message as read untuk trusted user.

        Args:
            provider: Identity provider
            external_id: External user ID (trusted source)
            message_id: Message ID
            display_name: Optional display name

        Returns:
            Updated Message object

        Raises:
            CoreClientError: Core error
        """
        if not message_id or not message_id.strip():
            raise ValueError("Message ID cannot be empty")

        await self.identity_service.resolve(
            provider=provider,
            external_id=external_id,
            display_name=display_name,
        )

        assertion = self.identity_service.assertion_builder.build_assertion(
            provider=provider,
            external_id=external_id,
            lifetime_seconds=60,
        )

        try:
            response = await self.client.mark_message_read(
                message_id=message_id,
                assertion=assertion,
            )
        except CoreClientError as e:
            logger.warning(f"Mark read failed: code={e.code}")
            raise

        return self._parse_message_response(response)

    def _generate_idempotency_key(self) -> str:
        """Generate unique idempotency key."""
        return str(uuid.uuid4())

    def _parse_message_response(self, data: dict) -> Message:
        """Parse dan validate message response dari Core."""
        if not isinstance(data, dict):
            raise ValueError(f"Invalid response type: {type(data)}")

        try:
            msg = Message(**data)
            logger.debug(f"Message parsed: id={msg.id}")
            return msg
        except Exception as e:
            logger.error(f"Failed to parse message: {str(e)}")
            raise ValueError("Invalid message response") from e

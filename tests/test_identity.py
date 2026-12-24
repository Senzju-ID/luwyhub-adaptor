"""Tests for Identity Resolution Service."""

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from luwyhub_adapter.assertion import IdentityAssertionBuilder
from luwyhub_adapter.client import CoreClient
from luwyhub_adapter.config import CoreConfig
from luwyhub_adapter.errors import AuthenticationError
from luwyhub_adapter.identity import (
    IdentityResolutionService,
    ResolvedIdentity,
)


@pytest.fixture
def test_key_pair():
    """Generate test Ed25519 key pair."""
    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")

    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    return private_pem, public_pem


@pytest.fixture
def config():
    """Create test configuration."""
    return CoreConfig(
        core_url="http://localhost:30223",
        integration_id="int-test-123",
        api_token="test-token",
        provider="whatsapp",
        ed25519_private_key="test-key",
    )


@pytest.fixture
def assertion_builder(test_key_pair, config):
    """Create assertion builder."""
    private_pem, _ = test_key_pair
    return IdentityAssertionBuilder(
        private_key_pem=private_pem,
        integration_id=config.integration_id,
    )


@pytest.fixture
def core_client(config):
    """Create core client for testing."""
    return CoreClient(config)


@pytest.fixture
def service(config, assertion_builder, core_client):
    """Create identity service."""
    return IdentityResolutionService(
        client=core_client,
        assertion_builder=assertion_builder,
        config=config,
    )


@pytest.mark.asyncio
async def test_resolve_new_identity(service, core_client, config):
    """Test resolving new identity."""
    mock_response = httpx.Response(
        200,
        json={
            "success": True,
            "data": {"user_id": "user-new-123", "is_new": True},
            "error": None,
        },
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )

    result = await service.resolve(
        provider="whatsapp",
        external_id="1234567890",
        display_name="Test User",
    )

    assert isinstance(result, ResolvedIdentity)
    assert result.user_id == "user-new-123"
    assert result.is_new is True
    await core_client.close()


@pytest.mark.asyncio
async def test_resolve_existing_identity(service, core_client, config):
    """Test resolving existing identity."""
    mock_response = httpx.Response(
        200,
        json={
            "success": True,
            "data": {"user_id": "user-existing-123", "is_new": False},
            "error": None,
        },
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )

    result = await service.resolve(
        provider="whatsapp",
        external_id="9876543210",
    )

    assert result.user_id == "user-existing-123"
    assert result.is_new is False
    await core_client.close()


@pytest.mark.asyncio
async def test_resolve_telegram_provider(service, core_client, config):
    """Test resolving identity from Telegram."""
    mock_response = httpx.Response(
        200,
        json={
            "success": True,
            "data": {"user_id": "user-tg-123", "is_new": True},
            "error": None,
        },
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )

    result = await service.resolve(
        provider="telegram",
        external_id="987654321",
    )

    assert result.user_id == "user-tg-123"
    await core_client.close()


def test_resolve_empty_provider(service):
    """Test resolve with empty provider raises ValueError."""
    with pytest.raises(ValueError, match="Provider cannot be empty"):
        # Using synchronous test since input validation is sync
        import asyncio

        asyncio.run(
            service.resolve(
                provider="",
                external_id="123",
            )
        )


def test_resolve_empty_external_id(service):
    """Test resolve with empty external_id raises ValueError."""
    with pytest.raises(ValueError, match="External ID cannot be empty"):
        import asyncio

        asyncio.run(
            service.resolve(
                provider="whatsapp",
                external_id="",
            )
        )


@pytest.mark.asyncio
async def test_resolve_authentication_error(service, core_client, config):
    """Test resolve with authentication error."""
    mock_response = httpx.Response(
        401,
        json={
            "success": False,
            "error": {"message": "Invalid credentials"},
        },
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )

    with pytest.raises(AuthenticationError):
        await service.resolve(
            provider="whatsapp",
            external_id="123",
        )
    await core_client.close()


@pytest.mark.asyncio
async def test_resolve_missing_user_id(service, core_client, config):
    """Test resolve with missing user_id in response."""
    mock_response = httpx.Response(
        200,
        json={
            "success": True,
            "data": {"is_new": True},  # missing user_id
            "error": None,
        },
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )

    with pytest.raises(ValueError, match="Invalid user_id"):
        await service.resolve(
            provider="whatsapp",
            external_id="123",
        )
    await core_client.close()


@pytest.mark.asyncio
async def test_resolve_missing_is_new(service, core_client, config):
    """Test resolve with missing is_new in response."""
    mock_response = httpx.Response(
        200,
        json={
            "success": True,
            "data": {"user_id": "user-123"},  # missing is_new
            "error": None,
        },
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )

    with pytest.raises(ValueError, match="Invalid is_new"):
        await service.resolve(
            provider="whatsapp",
            external_id="123",
        )
    await core_client.close()

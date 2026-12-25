"""Tests for LuwyHub Core HTTP client."""

import httpx
import pytest
from luwyhub_adaptor.config import CoreConfig
from luwyhub_adaptor.services import CoreClient
from luwyhub_adaptor.services.errors import (
    AuthenticationError,
    AuthorizationError,
    InvalidResponseError,
    NotFoundError,
)


@pytest.fixture
def config():
    return CoreConfig(
        core_url="http://localhost:30223",
        integration_id="test-id",
        api_token="test-token",
        provider="whatsapp",
        ed25519_private_key="test-key",
    )


@pytest.mark.asyncio
async def test_client_connect(config):
    client = CoreClient(config)
    await client.connect()
    assert client._client is not None
    await client.close()
    assert client._client is None


@pytest.mark.asyncio
async def test_client_context_manager(config):
    async with CoreClient(config) as client:
        assert client._client is not None
    assert client._client is None


@pytest.mark.asyncio
async def test_request_success(config):
    mock_response = httpx.Response(
        200,
        json={"success": True, "data": {"user_id": "user-123"}, "error": None},
    )

    def mock_transport(request):
        return mock_response

    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(mock_transport),
    )
    result = await client._request("POST", "/api/v1/identities/resolve")
    assert result == {"user_id": "user-123"}
    await client.close()


@pytest.mark.asyncio
async def test_request_401(config):
    mock_response = httpx.Response(
        401,
        json={"success": False, "error": {"message": "Invalid token"}},
    )

    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )
    with pytest.raises(AuthenticationError):
        await client._request("POST", "/api/v1/identities/resolve")
    await client.close()


@pytest.mark.asyncio
async def test_request_403(config):
    mock_response = httpx.Response(
        403,
        json={"success": False, "error": {"message": "Access denied"}},
    )
    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )
    with pytest.raises(AuthorizationError):
        await client._request("POST", "/api/v1/identities/resolve")
    await client.close()


@pytest.mark.asyncio
async def test_request_404(config):
    mock_response = httpx.Response(
        404,
        json={"success": False, "error": {"message": "Not found"}},
    )
    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_response),
    )
    with pytest.raises(NotFoundError):
        await client._request("GET", "/api/v1/messages/msg-123")
    await client.close()


@pytest.mark.asyncio
async def test_request_invalid_json(config):
    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, content=b"invalid")
        ),
    )
    with pytest.raises(InvalidResponseError):
        await client._request("GET", "/api/v1/messages/msg-123")
    await client.close()


@pytest.mark.asyncio
async def test_auth_headers_in_request(config):
    captured_request = None

    def capture(request):
        nonlocal captured_request
        captured_request = request
        return httpx.Response(200, json={"success": True, "data": {}})

    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(capture),
    )
    await client._request("POST", "/api/v1/identities/resolve")
    assert captured_request.headers["x-integration-id"] == "test-id"
    assert captured_request.headers["x-integration-token"] == "test-token"
    await client.close()


@pytest.mark.asyncio
async def test_assertion_header_in_resolve_identity(config):
    captured_request = None

    def capture(request):
        nonlocal captured_request
        captured_request = request
        return httpx.Response(200, json={"success": True, "data": {"user_id": "u"}})

    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(capture),
    )
    await client.resolve_identity(
        provider="whatsapp", external_id="123", assertion="jwt-token"
    )
    assert captured_request.headers["x-luwy-identity-assertion"] == "jwt-token"
    await client.close()


@pytest.mark.asyncio
async def test_idempotency_key_in_send_message(config):
    captured_request = None

    def capture(request):
        nonlocal captured_request
        captured_request = request
        return httpx.Response(200, json={"success": True, "data": {"id": "m"}})

    client = CoreClient(config)
    client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(capture),
    )
    await client.send_message(
        recipient_id="user-123",
        content="Hello",
        assertion="jwt",
        idempotency_key="key-123",
    )
    assert captured_request.headers["idempotency-key"] == "key-123"
    await client.close()

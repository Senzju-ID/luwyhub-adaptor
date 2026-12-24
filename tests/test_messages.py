"""Tests for Message Service."""

from datetime import UTC, datetime

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from luwyhub_adapter.assertion import IdentityAssertionBuilder
from luwyhub_adapter.client import CoreClient
from luwyhub_adapter.config import CoreConfig
from luwyhub_adapter.errors import (
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
)
from luwyhub_adapter.identity import IdentityResolutionService
from luwyhub_adapter.messages import Message, MessageService


@pytest.fixture
def test_key_pair():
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
def config(test_key_pair):
    private_pem, _ = test_key_pair
    return CoreConfig(
        core_url="http://localhost:30223",
        integration_id="int-test-123",
        api_token="test-token",
        provider="whatsapp",
        ed25519_private_key=private_pem,
    )


@pytest.fixture
def core_client(config):
    return CoreClient(config)


@pytest.fixture
def identity_service(config, core_client):
    assertion_builder = IdentityAssertionBuilder(
        private_key_pem=config.ed25519_private_key,
        integration_id=config.integration_id,
    )
    return IdentityResolutionService(
        client=core_client,
        assertion_builder=assertion_builder,
        config=config,
    )


@pytest.fixture
def message_service(core_client, identity_service):
    return MessageService(
        client=core_client,
        identity_service=identity_service,
    )


@pytest.mark.asyncio
async def test_send_message_success(message_service, core_client, config):
    now_iso = datetime.now(UTC).isoformat()
    mock_identity = httpx.Response(
        200,
        json={"success": True, "data": {"user_id": "usr-sender-1", "is_new": False}},
    )
    mock_send = httpx.Response(
        201,
        json={
            "success": True,
            "data": {
                "id": "msg-123",
                "sender_id": "usr-sender-1",
                "recipient_id": "usr-rec-2",
                "content": "Hello World",
                "created_at": now_iso,
                "read_at": None,
            },
        },
    )

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return mock_identity
        if "/messages" in str(request.url):
            assert "idempotency-key" in request.headers
            assert request.headers["x-luwy-identity-assertion"] != ""
            return mock_send
        return httpx.Response(404)

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )

    msg = await message_service.send_message(
        provider="whatsapp",
        external_id="+62812345678",
        recipient_id="usr-rec-2",
        content="Hello World",
    )

    assert isinstance(msg, Message)
    assert msg.id == "msg-123"
    assert msg.sender_id == "usr-sender-1"
    assert msg.recipient_id == "usr-rec-2"
    assert msg.content == "Hello World"
    await core_client.close()


@pytest.mark.asyncio
async def test_send_message_validation_error(message_service):
    with pytest.raises(ValueError, match="Recipient ID cannot be empty"):
        await message_service.send_message(
            provider="whatsapp", external_id="123", recipient_id="", content="hi"
        )

    with pytest.raises(ValueError, match="Content cannot be empty"):
        await message_service.send_message(
            provider="whatsapp", external_id="123", recipient_id="rec-1", content="   "
        )


@pytest.mark.asyncio
async def test_send_message_identity_resolution_failed(
    message_service, core_client, config
):
    mock_identity = httpx.Response(
        401, json={"success": False, "error": {"message": "Invalid integration token"}}
    )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url,
        transport=httpx.MockTransport(lambda r: mock_identity),
    )

    with pytest.raises(AuthenticationError):
        await message_service.send_message(
            provider="whatsapp",
            external_id="+62812345678",
            recipient_id="usr-rec-2",
            content="Hello World",
        )
    await core_client.close()


@pytest.mark.asyncio
async def test_get_message_success(message_service, core_client, config):
    now_iso = datetime.now(UTC).isoformat()
    mock_identity = httpx.Response(
        200,
        json={"success": True, "data": {"user_id": "usr-sender-1", "is_new": False}},
    )
    mock_get = httpx.Response(
        200,
        json={
            "success": True,
            "data": {
                "id": "msg-123",
                "sender_id": "usr-sender-1",
                "recipient_id": "usr-rec-2",
                "content": "Secret Message",
                "created_at": now_iso,
                "read_at": now_iso,
            },
        },
    )

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return mock_identity
        if "/messages/msg-123" in str(request.url):
            return mock_get
        return httpx.Response(404)

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )

    msg = await message_service.get_message(
        provider="telegram",
        external_id="12345",
        message_id="msg-123",
    )

    assert msg.id == "msg-123"
    assert msg.content == "Secret Message"
    await core_client.close()


@pytest.mark.asyncio
async def test_get_message_not_found(message_service, core_client, config):
    mock_identity = httpx.Response(
        200,
        json={"success": True, "data": {"user_id": "usr-sender-1", "is_new": False}},
    )
    mock_404 = httpx.Response(
        404,
        json={
            "success": False,
            "error": {"message": "Message not found or access denied"},
        },
    )

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return mock_identity
        return mock_404

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )

    with pytest.raises(NotFoundError):
        await message_service.get_message(
            provider="telegram",
            external_id="12345",
            message_id="msg-999",
        )
    await core_client.close()


@pytest.mark.asyncio
async def test_mark_message_read_success(message_service, core_client, config):
    now_iso = datetime.now(UTC).isoformat()
    mock_identity = httpx.Response(
        200, json={"success": True, "data": {"user_id": "usr-rec-2", "is_new": False}}
    )
    mock_read = httpx.Response(
        200,
        json={
            "success": True,
            "data": {
                "id": "msg-123",
                "sender_id": "usr-sender-1",
                "recipient_id": "usr-rec-2",
                "content": "Hello",
                "created_at": now_iso,
                "read_at": now_iso,
            },
        },
    )

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return mock_identity
        if "/messages/msg-123/read" in str(request.url):
            assert request.method == "PATCH"
            return mock_read
        return httpx.Response(404)

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )

    msg = await message_service.mark_message_read(
        provider="whatsapp",
        external_id="+62812345678",
        message_id="msg-123",
    )

    assert msg.id == "msg-123"
    assert msg.read_at is not None
    await core_client.close()


@pytest.mark.asyncio
async def test_send_message_preserves_caller_idempotency_key_and_rejects_sender_override(
    message_service, core_client, config
):
    import json

    now_iso = datetime.now(UTC).isoformat()
    seen_keys = []

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {"user_id": "usr-resolved", "is_new": False},
                },
            )
        body = json.loads(request.content.decode("utf-8"))
        assert "sender_id" not in body
        seen_keys.append(request.headers["idempotency-key"])
        return httpx.Response(
            201,
            json={
                "success": True,
                "data": {
                    "id": "msg-idem-1",
                    "sender_id": "usr-resolved",
                    "recipient_id": body["recipient_id"],
                    "content": body["content"],
                    "created_at": now_iso,
                    "read_at": None,
                },
            },
        )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )

    msg1 = await message_service.send_message(
        provider="whatsapp",
        external_id="+628111",
        recipient_id="usr-2",
        content="Ping",
        idempotency_key="op-key-1",
    )
    await message_service.send_message(
        provider="whatsapp",
        external_id="+628111",
        recipient_id="usr-2",
        content="Ping",
        idempotency_key="op-key-1",
    )
    msg3 = await message_service.send_message(
        provider="whatsapp",
        external_id="+628111",
        recipient_id="usr-2",
        content="Ping",
    )

    assert msg1.sender_id == "usr-resolved"
    assert seen_keys[0] == "op-key-1"
    assert seen_keys[1] == "op-key-1"
    assert seen_keys[2] != "op-key-1"
    assert msg3.id == "msg-idem-1"
    await core_client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status_code,exc_name",
    [
        (400, "ValidationError"),
        (401, "AuthenticationError"),
        (403, "AuthorizationError"),
        (404, "NotFoundError"),
        (409, "ConflictError"),
        (429, "RateLimitError"),
        (500, "ServerError"),
    ],
)
async def test_send_message_http_errors_and_no_secret_leak(
    message_service, core_client, config, caplog, status_code, exc_name
):
    from luwyhub_adapter import errors

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return httpx.Response(
                200,
                json={"success": True, "data": {"user_id": "usr-1", "is_new": False}},
            )
        return httpx.Response(
            status_code,
            json={"success": False, "error": {"code": "ERR", "message": "Core failed"}},
        )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )
    expected_exc = getattr(errors, exc_name)

    with pytest.raises(expected_exc):
        await message_service.send_message(
            provider="whatsapp",
            external_id="+628111",
            recipient_id="usr-2",
            content="Hello",
        )

    assert config.api_token not in caplog.text
    assert "BEGIN PRIVATE KEY" not in caplog.text
    await core_client.close()


@pytest.mark.asyncio
async def test_send_message_timeout_and_invalid_response(
    message_service, core_client, config
):
    from luwyhub_adapter.errors import TimeoutError as ClientTimeoutError

    def timeout_handler(request):
        if "/identities/resolve" in str(request.url):
            return httpx.Response(
                200,
                json={"success": True, "data": {"user_id": "usr-1", "is_new": False}},
            )
        raise httpx.ReadTimeout("timed out")

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(timeout_handler)
    )

    with pytest.raises(ClientTimeoutError):
        await message_service.send_message(
            provider="whatsapp",
            external_id="+628111",
            recipient_id="usr-2",
            content="Hello",
        )
    await core_client.close()

    def invalid_handler(request):
        if "/identities/resolve" in str(request.url):
            return httpx.Response(
                200,
                json={"success": True, "data": {"user_id": "usr-1", "is_new": False}},
            )
        return httpx.Response(200, json={"success": True, "data": {"bad": "payload"}})

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(invalid_handler)
    )
    with pytest.raises(ValueError, match="Invalid message response"):
        await message_service.send_message(
            provider="whatsapp",
            external_id="+628111",
            recipient_id="usr-2",
            content="Hello",
        )
    await core_client.close()


@pytest.mark.asyncio
async def test_mark_read_authorization_error_and_no_inbox_method(
    message_service, core_client, config
):
    assert not hasattr(message_service, "list_messages")
    assert not hasattr(core_client, "list_messages")

    def handler(request):
        if "/identities/resolve" in str(request.url):
            return httpx.Response(
                200,
                json={"success": True, "data": {"user_id": "usr-1", "is_new": False}},
            )
        return httpx.Response(
            403, json={"success": False, "error": {"message": "Not recipient"}}
        )

    core_client._client = httpx.AsyncClient(
        base_url=config.core_url, transport=httpx.MockTransport(handler)
    )

    with pytest.raises(AuthorizationError):
        await message_service.mark_message_read(
            provider="telegram",
            external_id="999",
            message_id="msg-other",
        )
    await core_client.close()

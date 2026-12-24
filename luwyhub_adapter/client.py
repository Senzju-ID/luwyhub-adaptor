"""LuwyHub Core HTTP client."""

import logging
from typing import Any

import httpx

from .config import CoreConfig
from .errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    CoreClientError,
    InvalidResponseError,
    NotFoundError,
    RateLimitError,
    ServerError,
    ValidationError,
)
from .errors import ConnectionError as ClientConnectionError
from .errors import TimeoutError as ClientTimeoutError

logger = logging.getLogger(__name__)


class CoreClient:
    """Async HTTP client for LuwyHub Core API."""

    def __init__(self, config: CoreConfig):
        self.config = config
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def connect(self):
        if self._client is not None:
            return
        self._client = httpx.AsyncClient(
            base_url=self.config.core_url,
            timeout=self.config.http_timeout,
            follow_redirects=False,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        logger.debug(f"Connected to Core: {self.config.core_url}")

    async def close(self):
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            logger.debug("Closed Core client")

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("Client not connected")
        return self._client

    def _get_auth_headers(self) -> dict[str, str]:
        return {
            "x-integration-id": self.config.integration_id,
            "x-integration-token": self.config.api_token,
        }

    async def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs,
    ) -> dict[str, Any]:
        client = self._get_client()
        headers = kwargs.pop("headers", {})
        headers.update(self._get_auth_headers())

        try:
            response = await client.request(method, endpoint, headers=headers, **kwargs)
        except httpx.TimeoutException as e:
            logger.warning(f"Request timeout: {endpoint}")
            raise ClientTimeoutError(str(e)) from e
        except (httpx.ConnectError, httpx.NetworkError) as e:
            logger.warning(f"Connection error: {endpoint}")
            raise ClientConnectionError(str(e)) from e

        try:
            body = response.json()
        except Exception as e:
            logger.error(f"Invalid JSON: {endpoint}")
            raise InvalidResponseError(f"Invalid JSON: {str(e)}") from e

        if not isinstance(body, dict) or "success" not in body:
            raise InvalidResponseError("Missing 'success' in response")

        if response.status_code == 401:
            raise AuthenticationError(body.get("error", {}).get("message"))
        elif response.status_code == 403:
            raise AuthorizationError(body.get("error", {}).get("message"))
        elif response.status_code == 404:
            raise NotFoundError(body.get("error", {}).get("message"))
        elif response.status_code == 400:
            raise ValidationError(body.get("error", {}).get("message"))
        elif response.status_code == 409:
            raise ConflictError(body.get("error", {}).get("message"))
        elif response.status_code == 429:
            raise RateLimitError(body.get("error", {}).get("message"))
        elif 500 <= response.status_code < 600:
            msg = body.get("error", {}).get("message")
            raise ServerError(response.status_code, msg)

        if body.get("success"):
            return body.get("data")

        error = body.get("error", {})
        raise CoreClientError(
            error.get("code", "UNKNOWN_ERROR"),
            error.get("message", "Unknown error"),
        )

    async def resolve_identity(
        self,
        provider: str,
        external_id: str,
        display_name: str | None = None,
        assertion: str = "",
    ) -> dict[str, Any]:
        headers = {"x-luwy-identity-assertion": assertion}
        return await self._request(
            "POST",
            "/api/v1/identities/resolve",
            json={
                "provider": provider,
                "external_id": external_id,
                "display_name": display_name,
            },
            headers=headers,
        )

    async def send_message(
        self,
        recipient_id: str,
        content: str,
        assertion: str = "",
        idempotency_key: str = "",
    ) -> dict[str, Any]:
        headers = {
            "x-luwy-identity-assertion": assertion,
            "idempotency-key": idempotency_key,
        }
        return await self._request(
            "POST",
            "/api/v1/messages",
            json={"recipient_id": recipient_id, "content": content},
            headers=headers,
        )

    async def get_message(
        self,
        message_id: str,
        assertion: str = "",
    ) -> dict[str, Any]:
        headers = {"x-luwy-identity-assertion": assertion}
        return await self._request(
            "GET",
            f"/api/v1/messages/{message_id}",
            headers=headers,
        )

    async def mark_message_read(
        self,
        message_id: str,
        assertion: str = "",
    ) -> dict[str, Any]:
        headers = {"x-luwy-identity-assertion": assertion}
        return await self._request(
            "PATCH",
            f"/api/v1/messages/{message_id}/read",
            headers=headers,
        )

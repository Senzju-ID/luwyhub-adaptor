"""LuwyHub Adapter - Hermes Plugin for LuwyHub Core.

Root entry point untuk Directory Loading Hermes.
Package: luwyhub_adaptor
Loader converts luwyhub-adaptor ke hermes_plugins.luwyhub_adaptor
"""

import asyncio
import hashlib
import logging
import threading
import uuid
from collections.abc import Coroutine
from typing import Any, TypeVar

from hermes_sdk import Plugin, SetupContext, ToolCall

try:
    from .config import CoreConfig
    from .services import (
        CoreClient,
        CoreClientError,
        IdentityAssertionBuilder,
        IdentityResolutionService,
        MessageService,
    )
except ImportError:
    from config import CoreConfig
    from services import (
        CoreClient,
        CoreClientError,
        IdentityAssertionBuilder,
        IdentityResolutionService,
        MessageService,
    )

__version__ = "0.3.0"
logger = logging.getLogger(__name__)
_ALLOWED_PROVIDERS = frozenset({"whatsapp", "telegram"})
_T = TypeVar("_T")
plugin = Plugin()

class _AsyncRunner:
    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._run_loop, name="luwyhub-http-loop", daemon=True
        )
        self._closed = False
        self._lock = threading.Lock()
        self._thread.start()
    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()
        self._loop.close()
    def run(self, coro: Coroutine[Any, Any, _T], timeout: float = 60.0) -> _T:
        with self._lock:
            if self._closed:
                raise RuntimeError("LuwyHub HTTP runner is closed")
            future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result(timeout=timeout)
    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5.0)

class _RuntimeState:
    def __init__(self, runner: _AsyncRunner, config: CoreConfig, client: CoreClient, message_service: MessageService) -> None:
        self.runner = runner
        self.config = config
        self.client = client
        self.message_service = message_service

_state: _RuntimeState | None = None
_state_lock = threading.Lock()

def _normalize_private_key(key_str: str) -> str:
    """Normalize Ed25519 private key PEM string.
    
    Handles:
    - Literal \\n escape sequences → newline characters
    - Wrapping quotes (single or double) → unwrap if matched
    - Leading/trailing whitespace → strip
    
    Returns normalized PEM string ready for cryptography.load_pem_private_key().
    """
    key = str(key_str or "").strip()
    
    if not key:
        return key
    
    if len(key) >= 2 and key[0] == key[-1] and key[0] in ("'", '"'):
        key = key[1:-1]
    
    key = key.replace("\\n", "\n").strip()
    return key

def _derive_idempotency_key(ctx: ToolCall, recipient_id: str, content: str) -> str | None:
    if not getattr(ctx, "task_id", None):
        return None
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    session_id = getattr(ctx, "session_id", "no-session")
    task_id = ctx.task_id
    material = f"luwyhub:{session_id}:{task_id}:{recipient_id}:{digest}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, material))

def _extract_trusted_identity(ctx: ToolCall) -> tuple[str, str, str | None]:
    origin = ctx.session.origin
    if origin is None:
        raise PermissionError("Action requires a trusted messaging session (WhatsApp or Telegram)")
    platform = (origin.platform or "").strip().lower()
    if platform not in _ALLOWED_PROVIDERS:
        raise PermissionError(f"Unsupported messaging provider: {platform or "empty"}")
    external_id = (origin.user_id or "").strip()
    if not external_id:
        raise PermissionError("Trusted session origin is missing user_id")
    display_name = (origin.user_name or "").strip() or None
    return platform, external_id, display_name

def _error_envelope(code: str, message: str) -> dict[str, Any]:
    return {"success": False, "data": None, "error": {"code": code, "message": message}}

def _run_tool_error(exc: Exception, fallback_code: str) -> dict[str, Any]:
    if isinstance(exc, PermissionError):
        return _error_envelope("UNTRUSTED_CONTEXT", str(exc))
    if isinstance(exc, ValueError):
        return _error_envelope("VALIDATION_ERROR", str(exc))
    if isinstance(exc, CoreClientError):
        return _error_envelope(exc.code, exc.message)
    logger.error("Unexpected tool failure: %s", type(exc).__name__)
    return _error_envelope(fallback_code, "Operation failed")

def _setup_impl(ctx: SetupContext):
    global _state
    with _state_lock:
        if _state is not None:
            return _cleanup_impl()
        core_url = str(ctx.services.secrets.get("LUWYHUB_CORE_URL") or "http://127.0.0.1:30223")
        integration_id = str(ctx.services.secrets.get("LUWYHUB_INTEGRATION_ID") or "")
        api_token = str(ctx.services.secrets.get("LUWYHUB_API_TOKEN") or "")
        provider = str(ctx.services.secrets.get("LUWYHUB_PROVIDER") or "")
        private_key = str(ctx.services.secrets.get("LUWYHUB_ED25519_PRIVATE_KEY") or "")
        if not (integration_id and api_token and provider and private_key):
            logger.debug("LuwyHub plugin setup: missing credentials, skipping initialization (probe mode?)")
            return _cleanup_impl
        
        private_key = _normalize_private_key(private_key)
        
        try:
            config = CoreConfig(
                core_url=core_url,
                integration_id=integration_id,
                api_token=api_token,
                provider=provider,
                ed25519_private_key=private_key,
            )
        except Exception as exc:
            raise ValueError("Invalid LuwyHub configuration; verify required credentials and core_url") from exc
        runner = _AsyncRunner()
        client = CoreClient(config)
        try:
            runner.run(client.connect())
        except Exception:
            runner.close()
            raise
        builder = IdentityAssertionBuilder(
            private_key_pem=config.ed25519_private_key,
            integration_id=config.integration_id,
        )
        identity_service = IdentityResolutionService(
            client=client,
            assertion_builder=builder,
            config=config,
        )
        message_service = MessageService(
            client=client,
            identity_service=identity_service,
        )
        _state = _RuntimeState(
            runner=runner,
            config=config,
            client=client,
            message_service=message_service,
        )
        logger.info("LuwyHub plugin initialized for %s", config.core_url)
    return _cleanup_impl

def _cleanup_impl() -> None:
    global _state
    with _state_lock:
        state = _state
        if state is None:
            return
        _state = None
    try:
        state.runner.run(state.client.close())
    except Exception as exc:
        logger.warning("Failed to close CoreClient cleanly: %s", type(exc).__name__)
    finally:
        state.runner.close()
    logger.info("LuwyHub plugin cleaned up")

def _send_message_impl(ctx: ToolCall, recipient_id: str, content: str) -> dict[str, Any]:
    state = _state
    if state is None:
        return _error_envelope("PLUGIN_NOT_INITIALIZED", "Plugin is not initialized")
    try:
        provider, external_id, display_name = _extract_trusted_identity(ctx)
        idempotency_key = _derive_idempotency_key(ctx, recipient_id, content)
        msg = state.runner.run(state.message_service.send_message(
            provider=provider, external_id=external_id, recipient_id=recipient_id,
            content=content, display_name=display_name, idempotency_key=idempotency_key,
        ))
        return {"success": True, "data": msg.model_dump(mode="json"), "error": None}
    except Exception as exc:
        return _run_tool_error(exc, "SEND_FAILED")

def _get_message_impl(ctx: ToolCall, message_id: str) -> dict[str, Any]:
    state = _state
    if state is None:
        return _error_envelope("PLUGIN_NOT_INITIALIZED", "Plugin is not initialized")
    try:
        provider, external_id, display_name = _extract_trusted_identity(ctx)
        msg = state.runner.run(state.message_service.get_message(
            provider=provider, external_id=external_id, message_id=message_id, display_name=display_name,
        ))
        return {"success": True, "data": msg.model_dump(mode="json"), "error": None}
    except Exception as exc:
        return _run_tool_error(exc, "GET_FAILED")

def _mark_message_read_impl(ctx: ToolCall, message_id: str) -> dict[str, Any]:
    state = _state
    if state is None:
        return _error_envelope("PLUGIN_NOT_INITIALIZED", "Plugin is not initialized")
    try:
        provider, external_id, display_name = _extract_trusted_identity(ctx)
        msg = state.runner.run(state.message_service.mark_message_read(
            provider=provider, external_id=external_id, message_id=message_id, display_name=display_name,
        ))
        return {"success": True, "data": msg.model_dump(mode="json"), "error": None}
    except Exception as exc:
        return _run_tool_error(exc, "MARK_READ_FAILED")

def _resolve_identity_impl(ctx: ToolCall) -> dict[str, Any]:
    state = _state
    if state is None:
        return _error_envelope("PLUGIN_NOT_INITIALIZED", "Plugin is not initialized")
    try:
        provider, external_id, display_name = _extract_trusted_identity(ctx)
        resolved = state.runner.run(state.message_service.identity_service.resolve(
            provider=provider, external_id=external_id, display_name=display_name,
        ))
        return {"success": True, "data": resolved.model_dump(mode="json"), "error": None}
    except Exception as exc:
        return _run_tool_error(exc, "RESOLVE_FAILED")

@plugin.setup
def setup(ctx: SetupContext):
    return _setup_impl(ctx)

@plugin.tool(summary="Send a message to an internal LuwyHub user")
def send_message(ctx: ToolCall, recipient_id: str, content: str) -> dict[str, Any]:
    return _send_message_impl(ctx, recipient_id, content)

@plugin.tool(summary="Get message details by ID")
def get_message(ctx: ToolCall, message_id: str) -> dict[str, Any]:
    return _get_message_impl(ctx, message_id)

@plugin.tool(summary="Mark a message as read")
def mark_message_read(ctx: ToolCall, message_id: str) -> dict[str, Any]:
    return _mark_message_read_impl(ctx, message_id)

@plugin.tool(summary="Resolve WhatsApp or Telegram identity without sending a message")
def resolve_identity(ctx: ToolCall) -> dict[str, Any]:
    return _resolve_identity_impl(ctx)


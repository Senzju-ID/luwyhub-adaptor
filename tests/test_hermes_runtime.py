"""Real Hermes SDK runtime tests (TestHost + FakeServices + local HTTP mock)."""

import importlib.util
import json
import sys
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

hermes_sdk = pytest.importorskip("hermes_sdk")
if getattr(hermes_sdk, "__hermes_test_stub__", False):
    pytest.skip("real hermes_sdk not installed in this environment", allow_module_level=True)
from hermes_sdk import SessionOrigin  # noqa: E402
from hermes_sdk.testing import FakeServices, FakeSession, TestHost  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_plugin_module():
    pkg_name = "luwyhub_adaptor_runtime_pkg"
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        REPO_ROOT / "__init__.py",
        submodule_search_locations=[str(REPO_ROOT)],
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = module
    spec.loader.exec_module(module)
    return module


def _generate_keypair() -> tuple[str, str]:
    priv = ed25519.Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = (
        priv.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("utf-8")
    )
    return priv_pem, pub_pem


def _start_mock_core(pub_pem: str, expected_id: str, expected_token: str):
    state = {"seen_jti": set(), "messages": {}, "idem": {}, "requests": []}
    now_iso = datetime.now(UTC).isoformat()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send(self, code: int, payload: dict):
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _verify(self):
            if (
                self.headers.get("x-integration-id") != expected_id
                or self.headers.get("x-integration-token") != expected_token
            ):
                self._send(
                    401,
                    {
                        "success": False,
                        "error": {"code": "UNAUTHORIZED", "message": "bad"},
                    },
                )
                return None
            claims = jwt.decode(
                self.headers.get("x-luwy-identity-assertion", ""),
                pub_pem,
                algorithms=["EdDSA"],
                audience="luwyhub-core",
                issuer="luwyhub-adapter",
            )
            if claims["jti"] in state["seen_jti"]:
                self._send(
                    409,
                    {
                        "success": False,
                        "error": {"code": "REPLAY", "message": "reused"},
                    },
                )
                return None
            state["seen_jti"].add(claims["jti"])
            return claims

        def do_POST(self):
            claims = self._verify()
            if claims is None:
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            state["requests"].append(
                ("POST", self.path, claims["sub"], self.headers.get("idempotency-key"))
            )
            if self.path == "/api/v1/identities/resolve":
                uid = f"usr-{claims['provider']}-{claims['sub']}"
                self._send(
                    200,
                    {
                        "success": True,
                        "data": {"user_id": uid, "is_new": False},
                        "error": None,
                    },
                )
                return
            if self.path == "/api/v1/messages":
                key = self.headers.get("idempotency-key", "")
                if key in state["idem"]:
                    self._send(
                        200,
                        {"success": True, "data": state["idem"][key], "error": None},
                    )
                    return
                msg = {
                    "id": f"msg-{len(state['messages']) + 1}",
                    "sender_id": f"usr-{claims['provider']}-{claims['sub']}",
                    "recipient_id": body["recipient_id"],
                    "content": body["content"],
                    "created_at": now_iso,
                    "read_at": None,
                }
                state["messages"][msg["id"]] = msg
                state["idem"][key] = msg
                self._send(201, {"success": True, "data": msg, "error": None})
                return
            self._send(
                404,
                {"success": False, "error": {"code": "NOT_FOUND", "message": "nope"}},
            )

        def do_GET(self):
            claims = self._verify()
            if claims is None:
                return
            msg = state["messages"].get(self.path.rsplit("/", 1)[-1])
            if not msg:
                self._send(
                    404,
                    {
                        "success": False,
                        "error": {"code": "NOT_FOUND", "message": "missing"},
                    },
                )
                return
            self._send(200, {"success": True, "data": msg, "error": None})

        def do_PATCH(self):
            claims = self._verify()
            if claims is None:
                return
            parts = self.path.strip("/").split("/")
            mid = parts[3] if len(parts) >= 5 else ""
            msg = state["messages"].get(mid)
            uid = f"usr-{claims['provider']}-{claims['sub']}"
            if not msg or msg["recipient_id"] != uid:
                self._send(
                    403,
                    {
                        "success": False,
                        "error": {"code": "FORBIDDEN", "message": "denied"},
                    },
                )
                return
            msg["read_at"] = now_iso
            self._send(200, {"success": True, "data": msg, "error": None})

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, state


def _secrets(url: str, priv_pem: str, iid: str = "int-rt", token: str = "tok-rt"):
    return {
        "LUWYHUB_CORE_URL": url,
        "LUWYHUB_INTEGRATION_ID": iid,
        "LUWYHUB_API_TOKEN": token,
        "LUWYHUB_PROVIDER": "whatsapp",
        "LUWYHUB_ED25519_PRIVATE_KEY": priv_pem,
    }


def test_hermes_tools_registered_and_flow_via_mock_http():
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, state = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        wa_origin = SessionOrigin(
            platform="whatsapp",
            chat_id="c1",
            chat_type="dm",
            user_id="+628111",
            user_name="Alice",
        )
        services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(session_id="sess-1", origin=wa_origin),
        )
        with TestHost(mod.plugin, services=services) as host:
            tool_names = sorted(t.name for t in mod.plugin.tools)
            assert tool_names == ["get_message", "mark_message_read", "resolve_identity", "send_message"]

            res1 = host.call_tool(
                "send_message",
                {"recipient_id": "usr-telegram-999", "content": "Hello"},
                task_id="task-1",
            )
            assert res1["success"] is True
            assert res1["data"]["sender_id"] == "usr-whatsapp-+628111"
            msg_id = res1["data"]["id"]

            res2 = host.call_tool(
                "send_message",
                {"recipient_id": "usr-telegram-999", "content": "Hello"},
                task_id="task-1",
            )
            assert res2["success"] is True
            assert res2["data"]["id"] == msg_id

            send_keys = [r[3] for r in state["requests"] if r[1] == "/api/v1/messages"]
            assert len(send_keys) == 2
            assert send_keys[0] == send_keys[1]

            host.call_tool(
                "send_message",
                {"recipient_id": "usr-telegram-999", "content": "Hello"},
                task_id="task-2",
            )
            send_keys = [r[3] for r in state["requests"] if r[1] == "/api/v1/messages"]
            assert send_keys[2] != send_keys[0]

            got = host.call_tool("get_message", {"message_id": msg_id})
            assert got["success"] is True
            assert got["data"]["id"] == msg_id

            denied = host.call_tool("mark_message_read", {"message_id": msg_id})
            assert denied["success"] is False

        assert mod._state is None

        tg_origin = SessionOrigin(
            platform="telegram",
            chat_id="c2",
            chat_type="dm",
            user_id="999",
            user_name="Bob",
        )
        tg_services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(session_id="sess-2", origin=tg_origin),
        )
        with TestHost(mod.plugin, services=tg_services) as host:
            marked = host.call_tool("mark_message_read", {"message_id": msg_id})
            assert marked["success"] is True
            assert marked["data"]["read_at"] is not None
        assert mod._state is None
    finally:
        server.shutdown()
        server.server_close()


def test_hermes_rejects_untrusted_context_and_model_identity_args():
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, _ = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"

        s_none = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(session_id="sess-no-origin", origin=None),
        )
        with TestHost(mod.plugin, services=s_none) as host:
            res = host.call_tool(
                "send_message", {"recipient_id": "u2", "content": "hi"}
            )
            assert res["success"] is False
            assert res["error"]["code"] == "UNTRUSTED_CONTEXT"

        s_bad = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(
                session_id="sess-discord",
                origin=SessionOrigin(platform="discord", chat_id="c", user_id="1"),
            ),
        )
        with TestHost(mod.plugin, services=s_bad) as host:
            res = host.call_tool("get_message", {"message_id": "msg-1"})
            assert res["success"] is False
            assert res["error"]["code"] == "UNTRUSTED_CONTEXT"

        s_empty = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(
                session_id="sess-empty",
                origin=SessionOrigin(platform="whatsapp", chat_id="c", user_id=""),
            ),
        )
        with TestHost(mod.plugin, services=s_empty) as host:
            res = host.call_tool("mark_message_read", {"message_id": "msg-1"})
            assert res["success"] is False
            assert res["error"]["code"] == "UNTRUSTED_CONTEXT"

        s_ok = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(
                session_id="sess-ok",
                origin=SessionOrigin(platform="whatsapp", chat_id="c", user_id="+6281"),
            ),
        )
        with TestHost(mod.plugin, services=s_ok) as host:
            with pytest.raises((ValueError, hermes_sdk.tools.ArgumentError)):
                host.call_tool(
                    "send_message",
                    {"recipient_id": "u2", "content": "hi", "sender_id": "spoofed"},
                )
    finally:
        server.shutdown()


def test_resolve_identity_success():
    """Test resolve_identity returns user_id from trusted context."""
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, state = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        wa_origin = SessionOrigin(
            platform="whatsapp",
            chat_id="c1",
            chat_type="dm",
            user_id="+628111",
            user_name="Alice",
        )
        services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(session_id="sess-resolve", origin=wa_origin),
        )
        with TestHost(mod.plugin, services=services) as host:
            res = host.call_tool("resolve_identity", {})
            assert res["success"] is True
            assert res["data"]["user_id"] == "usr-whatsapp-+628111"
            assert res["data"]["is_new"] is False
            assert res["error"] is None
    finally:
        server.shutdown()
        server.server_close()


def test_resolve_identity_telegram():
    """Test resolve_identity with Telegram provider."""
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, state = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        tg_origin = SessionOrigin(
            platform="telegram",
            chat_id="c2",
            chat_type="dm",
            user_id="987654321",
            user_name="Bob",
        )
        services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(session_id="sess-resolve-tg", origin=tg_origin),
        )
        with TestHost(mod.plugin, services=services) as host:
            res = host.call_tool("resolve_identity", {})
            assert res["success"] is True
            assert res["data"]["user_id"] == "usr-telegram-987654321"
            assert res["data"]["is_new"] is False
    finally:
        server.shutdown()
        server.server_close()


def test_resolve_identity_untrusted_context():
    """Test resolve_identity rejects untrusted context."""
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, _ = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(session_id="sess-no-origin", origin=None),
        )
        with TestHost(mod.plugin, services=services) as host:
            res = host.call_tool("resolve_identity", {})
            assert res["success"] is False
            assert res["error"]["code"] == "UNTRUSTED_CONTEXT"
    finally:
        server.shutdown()
        server.server_close()


def test_resolve_identity_unsupported_provider():
    """Test resolve_identity rejects unsupported provider."""
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, _ = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(
                session_id="sess-discord",
                origin=SessionOrigin(platform="discord", chat_id="c", user_id="1"),
            ),
        )
        with TestHost(mod.plugin, services=services) as host:
            res = host.call_tool("resolve_identity", {})
            assert res["success"] is False
            assert res["error"]["code"] == "UNTRUSTED_CONTEXT"
    finally:
        server.shutdown()
        server.server_close()


def test_resolve_identity_missing_user_id():
    """Test resolve_identity with empty user_id in context."""
    mod = _load_plugin_module()
    priv_pem, pub_pem = _generate_keypair()
    server, _ = _start_mock_core(pub_pem, "int-rt", "tok-rt")
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        services = FakeServices(
            secrets=_secrets(url, priv_pem),
            session=FakeSession(
                session_id="sess-empty",
                origin=SessionOrigin(platform="whatsapp", chat_id="c", user_id=""),
            ),
        )
        with TestHost(mod.plugin, services=services) as host:
            res = host.call_tool("resolve_identity", {})
            assert res["success"] is False
            assert res["error"]["code"] == "UNTRUSTED_CONTEXT"
    finally:
        server.shutdown()
        server.server_close()

        server.server_close()

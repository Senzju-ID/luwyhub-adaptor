"""Test optional Hermes SDK import behavior."""

import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import patch


def _make_stub_hermes_sdk() -> types.ModuleType:
    stub = types.ModuleType("hermes_sdk")
    stub.SetupContext = object
    stub.ToolCall = object

    class Plugin:
        def __init__(self):
            self._tools = {}
            self._setup = None

        def setup(self, fn):
            self._setup = fn
            return fn

        def tool(self, **kwargs):
            def decorator(fn):
                self._tools[fn.__name__] = fn
                return fn

            return decorator

    stub.Plugin = Plugin
    return stub


def test_import_without_hermes_sdk():
    """Root plugin requires real hermes_sdk at runtime and works when SDK is provided in test."""
    pkg_name = "luwyhub_adaptor_opt_test"
    for name in list(sys.modules):
        if name == pkg_name or name.startswith(f"{pkg_name}."):
            del sys.modules[name]

    root = Path(__file__).resolve().parent.parent
    pkg_init = root / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        pkg_init,
        submodule_search_locations=[str(root)],
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = mod

    with patch.dict(sys.modules, {"hermes_sdk": _make_stub_hermes_sdk()}):
        spec.loader.exec_module(mod)

    assert hasattr(mod, "_setup_impl")
    assert hasattr(mod, "_send_message_impl")
    assert hasattr(mod, "_get_message_impl")
    assert hasattr(mod, "_mark_message_read_impl")
    assert hasattr(mod, "_resolve_identity_impl")
    assert set(mod.plugin._tools.keys()) == {
        "send_message",
        "get_message",
        "mark_message_read",
        "resolve_identity",
    }

    for name in list(sys.modules):
        if name == pkg_name or name.startswith(f"{pkg_name}."):
            del sys.modules[name]



"""Pytest configuration: load the root plugin directory as a Python package.

Mirrors Hermes Directory Loading (which imports ``<plugin_dir>/__init__.py`` as
``hermes_plugins.<slug>`` with ``submodule_search_locations=[str(plugin_dir)]``).
In dev environments without ``hermes_sdk`` installed, a test-only stub is injected
only if ``hermes_sdk`` is unavailable.
"""

import importlib.util
import sys
import types
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PKG_NAME = "luwyhub_adaptor"

if "hermes_sdk" not in sys.modules:
    try:
        import hermes_sdk  # noqa: F401
    except ImportError:
        stub = types.ModuleType("hermes_sdk")
        stub.__hermes_test_stub__ = True
        stub.SetupContext = object
        stub.ToolCall = object

        class _TestPlugin:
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

        stub.Plugin = _TestPlugin
        sys.modules["hermes_sdk"] = stub

if PKG_NAME not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        PKG_NAME,
        REPO_ROOT / "__init__.py",
        submodule_search_locations=[str(REPO_ROOT)],
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[PKG_NAME] = module
    spec.loader.exec_module(module)


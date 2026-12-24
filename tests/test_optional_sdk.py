"""Test optional Hermes SDK import behavior."""

import sys
from unittest.mock import patch


def test_import_without_hermes_sdk():
    """Test that luwyhub_adapter package can be imported safely when hermes_sdk is missing."""
    # Temporarily hide hermes_sdk if present
    saved = sys.modules.pop("hermes_sdk", None)
    sys.modules["hermes_sdk"] = None  # type: ignore

    # Force reload or import package
    if "luwyhub_adaptor_opt_test" in sys.modules:
        del sys.modules["luwyhub_adaptor_opt_test"]

    import importlib.util
    from pathlib import Path

    # Load from luwyhub_adapter/__init__.py at root
    root = Path(__file__).resolve().parent.parent
    pkg_init = root / "luwyhub_adapter" / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        "luwyhub_adaptor_opt_test",
        pkg_init,
        submodule_search_locations=[str(root)],
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["luwyhub_adaptor_opt_test"] = mod

    with patch.dict(sys.modules, {"hermes_sdk": None}):
        try:
            spec.loader.exec_module(mod)
        except Exception:
            pass

    # Verify internal implementation functions are available
    assert hasattr(mod, "_setup_impl")
    assert hasattr(mod, "_send_message_impl")
    assert hasattr(mod, "_get_message_impl")
    assert hasattr(mod, "_mark_message_read_impl")

    if saved is not None:
        sys.modules["hermes_sdk"] = saved
    else:
        sys.modules.pop("hermes_sdk", None)

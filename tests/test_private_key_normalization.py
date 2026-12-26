"""Tests for private key normalization in plugin setup."""

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519


@pytest.fixture
def test_private_key_pem():
    """Generate test Ed25519 private key in PEM format."""
    private_key = ed25519.Ed25519PrivateKey.generate()
    pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    return pem


def test_normalize_private_key_real_newlines(test_private_key_pem):
    """Test normalization preserves PEM with real newlines."""
    # Import the normalization function
    import importlib.util
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "luwyhub_adaptor_norm_test",
        repo_root / "__init__.py",
        submodule_search_locations=[str(repo_root)],
    )
    
    # Setup mock hermes_sdk if needed
    if "hermes_sdk" not in sys.modules:
        import types
        stub = types.ModuleType("hermes_sdk")
        stub.SetupContext = object
        stub.ToolCall = object
        class _TestPlugin:
            def setup(self, fn):
                return fn
            def tool(self, **kwargs):
                return lambda fn: fn
        stub.Plugin = _TestPlugin
        sys.modules["hermes_sdk"] = stub
    
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    result = module._normalize_private_key(test_private_key_pem)
    # Result is stripped (trailing newline removed)
    assert result == test_private_key_pem.strip()
    assert "-----BEGIN PRIVATE KEY-----" in result
    assert "-----END PRIVATE KEY-----" in result
    assert "\n" in result


def test_normalize_private_key_literal_newlines(test_private_key_pem):
    """Test normalization converts literal \\n to actual newlines."""
    import importlib.util
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "luwyhub_adaptor_norm_test2",
        repo_root / "__init__.py",
        submodule_search_locations=[str(repo_root)],
    )
    
    if "hermes_sdk" not in sys.modules:
        import types
        stub = types.ModuleType("hermes_sdk")
        stub.SetupContext = object
        stub.ToolCall = object
        class _TestPlugin:
            def setup(self, fn):
                return fn
            def tool(self, **kwargs):
                return lambda fn: fn
        stub.Plugin = _TestPlugin
        sys.modules["hermes_sdk"] = stub
    
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    # Create PEM with literal \n (escaped)
    pem_escaped = test_private_key_pem.replace("\n", "\\n")
    result = module._normalize_private_key(pem_escaped)
    
    # Should have actual newlines now
    assert "\n" in result
    assert "\\n" not in result
    assert "-----BEGIN PRIVATE KEY-----" in result
    assert "-----END PRIVATE KEY-----" in result


def test_normalize_private_key_double_quoted(test_private_key_pem):
    """Test normalization unwraps double-quoted PEM."""
    import importlib.util
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "luwyhub_adaptor_norm_test3",
        repo_root / "__init__.py",
        submodule_search_locations=[str(repo_root)],
    )
    
    if "hermes_sdk" not in sys.modules:
        import types
        stub = types.ModuleType("hermes_sdk")
        stub.SetupContext = object
        stub.ToolCall = object
        class _TestPlugin:
            def setup(self, fn):
                return fn
            def tool(self, **kwargs):
                return lambda fn: fn
        stub.Plugin = _TestPlugin
        sys.modules["hermes_sdk"] = stub
    
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    pem_quoted = f'"{test_private_key_pem}"'
    result = module._normalize_private_key(pem_quoted)
    
    # Result stripped (quotes and trailing newline removed)
    assert result == test_private_key_pem.strip()
    assert '"' not in result


def test_normalize_private_key_single_quoted(test_private_key_pem):
    """Test normalization unwraps single-quoted PEM."""
    import importlib.util
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "luwyhub_adaptor_norm_test4",
        repo_root / "__init__.py",
        submodule_search_locations=[str(repo_root)],
    )
    
    if "hermes_sdk" not in sys.modules:
        import types
        stub = types.ModuleType("hermes_sdk")
        stub.SetupContext = object
        stub.ToolCall = object
        class _TestPlugin:
            def setup(self, fn):
                return fn
            def tool(self, **kwargs):
                return lambda fn: fn
        stub.Plugin = _TestPlugin
        sys.modules["hermes_sdk"] = stub
    
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    pem_quoted = f"'{test_private_key_pem}'"
    result = module._normalize_private_key(pem_quoted)
    
    # Result stripped (quotes and trailing newline removed)
    assert result == test_private_key_pem.strip()
    assert "'" not in result

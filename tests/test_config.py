"""Tests for LuwyHub Adapter configuration."""

import pytest
from luwyhub_adapter.config import CoreConfig


def test_config_valid():
    """Test valid configuration."""
    config = CoreConfig(
        core_url="http://localhost:30223",
        integration_id="test-integration",
        api_token="test-token",
        provider="whatsapp",
        ed25519_private_key="-----BEGIN PRIVATE KEY-----\ntest\n"
        "-----END PRIVATE KEY-----",
    )
    assert config.core_url == "http://localhost:30223"
    assert config.integration_id == "test-integration"
    assert config.provider == "whatsapp"


def test_config_missing_required():
    """Test configuration with missing required fields."""
    with pytest.raises(ValueError):
        CoreConfig(
            core_url="http://localhost:30223",
        )


def test_config_repr_redacts_credentials():
    """Test that repr doesn't show sensitive fields."""
    config = CoreConfig(
        core_url="http://localhost:30223",
        integration_id="test-integration",
        api_token="secret-token",
        provider="whatsapp",
        ed25519_private_key="-----BEGIN PRIVATE KEY-----\ntest\n"
        "-----END PRIVATE KEY-----",
    )
    repr_str = repr(config)
    assert "secret-token" not in repr_str
    assert "PRIVATE KEY" not in repr_str
    assert "test-integration" in repr_str
    assert "whatsapp" in repr_str

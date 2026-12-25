"""Tests for Ed25519 Identity Assertion builder."""

import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from luwyhub_adaptor.services import (
    IdentityAssertionBuilder,
    IdentityAssertionPayload,
)


@pytest.fixture
def test_key_pair():
    """Generate test Ed25519 key pair."""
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
def builder(test_key_pair):
    """Create assertion builder with test key."""
    private_pem, _ = test_key_pair
    return IdentityAssertionBuilder(
        private_key_pem=private_pem,
        integration_id="int-test-123",
    )


def test_builder_init(builder):
    """Test builder initialization."""
    assert builder.integration_id == "int-test-123"
    assert builder.ISSUER == "luwyhub-adapter"
    assert builder.AUDIENCE == "luwyhub-core"
    assert builder.ALGORITHM == "EdDSA"


def test_builder_repr_redacts_key(builder):
    """Test that repr doesn't show private key."""
    repr_str = repr(builder)
    assert "int-test-123" in repr_str
    assert "EdDSA" in repr_str
    assert "BEGIN PRIVATE KEY" not in repr_str


def test_build_assertion_success(builder):
    """Test successful assertion building."""
    token = builder.build_assertion(
        provider="whatsapp",
        external_id="1234567890",
        lifetime_seconds=60,
    )
    assert isinstance(token, str)
    assert token.count(".") == 2  # JWT has 3 parts


def test_assertion_payload_structure(builder):
    """Test assertion payload has correct structure."""
    token = builder.build_assertion(
        provider="telegram",
        external_id="user-id-123",
        lifetime_seconds=30,
    )

    # Decode without verification
    payload = jwt.decode(
        token, options={"verify_signature": False}, algorithms=["EdDSA"]
    )

    assert payload["iss"] == "luwyhub-adapter"
    assert payload["aud"] == "luwyhub-core"
    assert payload["sub"] == "user-id-123"
    assert payload["provider"] == "telegram"
    assert payload["integration_id"] == "int-test-123"
    assert "iat" in payload
    assert "exp" in payload
    assert "jti" in payload
    assert len(payload["jti"]) == 32  # 16 bytes hex = 32 chars


def test_assertion_lifetime_validation(builder):
    """Test lifetime is correctly set."""
    token = builder.build_assertion(
        provider="whatsapp",
        external_id="user-123",
        lifetime_seconds=45,
    )

    payload = jwt.decode(
        token, options={"verify_signature": False}, algorithms=["EdDSA"]
    )
    lifetime = payload["exp"] - payload["iat"]
    assert lifetime == 45


def test_assertion_exceeds_max_lifetime(builder):
    """Test assertion with lifetime > 60s is rejected."""
    with pytest.raises(ValueError, match="Lifetime exceeds maximum"):
        builder.build_assertion(
            provider="whatsapp",
            external_id="user-123",
            lifetime_seconds=61,
        )


def test_assertion_negative_lifetime(builder):
    """Test assertion with negative lifetime is rejected."""
    with pytest.raises(ValueError, match="Lifetime must be positive"):
        builder.build_assertion(
            provider="whatsapp",
            external_id="user-123",
            lifetime_seconds=-1,
        )


def test_assertion_zero_lifetime(builder):
    """Test assertion with zero lifetime is rejected."""
    with pytest.raises(ValueError, match="Lifetime must be positive"):
        builder.build_assertion(
            provider="whatsapp",
            external_id="user-123",
            lifetime_seconds=0,
        )


def test_assertion_empty_provider(builder):
    """Test assertion with empty provider is rejected."""
    with pytest.raises(ValueError, match="Provider cannot be empty"):
        builder.build_assertion(
            provider="",
            external_id="user-123",
        )


def test_assertion_empty_external_id(builder):
    """Test assertion with empty external_id is rejected."""
    with pytest.raises(ValueError, match="External ID cannot be empty"):
        builder.build_assertion(
            provider="whatsapp",
            external_id="",
        )


def test_assertion_signature_verification(builder, test_key_pair):
    """Test assertion signature can be verified with public key."""
    _, public_pem = test_key_pair

    token = builder.build_assertion(
        provider="whatsapp",
        external_id="user-123",
    )

    payload = jwt.decode(
        token,
        public_pem,
        algorithms=["EdDSA"],
        audience="luwyhub-core",
        issuer="luwyhub-adapter",
    )

    assert payload["sub"] == "user-123"


def test_assertion_signature_verification_fails_with_wrong_key(builder, test_key_pair):
    """Test assertion verification fails with wrong public key."""
    other_private = ed25519.Ed25519PrivateKey.generate()
    other_public_pem = (
        other_private.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("utf-8")
    )

    token = builder.build_assertion(
        provider="whatsapp",
        external_id="user-123",
    )

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            token,
            other_public_pem,
            algorithms=["EdDSA"],
        )


def test_assertion_modified_token_fails_verification(builder, test_key_pair):
    """Test modified assertion fails verification."""
    _, public_pem = test_key_pair

    token = builder.build_assertion(
        provider="whatsapp",
        external_id="user-123",
    )

    parts = token.split(".")
    modified_payload = chr(ord(parts[1][0]) ^ 1) + parts[1][1:]
    modified_token = f"{parts[0]}.{modified_payload}.{parts[2]}"

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            modified_token,
            public_pem,
            algorithms=["EdDSA"],
        )


def test_assertion_header_algorithm(builder):
    """Test assertion header uses EdDSA algorithm."""
    token = builder.build_assertion(
        provider="whatsapp",
        external_id="user-123",
    )
    header = jwt.get_unverified_header(token)
    assert header["alg"] == "EdDSA"


def test_payload_model_validation():
    """Test IdentityAssertionPayload validates empty subject."""
    with pytest.raises(ValueError, match="Subject cannot be empty"):
        IdentityAssertionPayload(
            iss="luwyhub-adapter",
            aud="luwyhub-core",
            sub="",
            provider="whatsapp",
            integration_id="int-123",
            iat=int(time.time()),
            exp=int(time.time()) + 60,
            jti="test-jti",
        )


def test_payload_model_validation_jti():
    """Test IdentityAssertionPayload validates empty JTI."""
    with pytest.raises(ValueError, match="JTI cannot be empty"):
        IdentityAssertionPayload(
            iss="luwyhub-adapter",
            aud="luwyhub-core",
            sub="user-123",
            provider="whatsapp",
            integration_id="int-123",
            iat=int(time.time()),
            exp=int(time.time()) + 60,
            jti="",
        )

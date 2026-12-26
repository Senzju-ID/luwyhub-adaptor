# resolve_identity Tool Documentation

## Overview

Native diagnostic tool untuk menguji identity resolution melalui trusted WhatsApp/Telegram session tanpa mengirim pesan.

## Implementation

| Component | File | Lines |
|-----------|------|-------|
| Tool registration | __init__.py | 252-254 |
| Implementation | __init__.py | 223-234 |
| Plugin manifest | plugin.yaml | 7 |
| Unit tests | tests/test_hermes_runtime.py | 342-461 |

## Response

### Success

```json
{
  "success": true,
  "data": {
    "user_id": "usr-whatsapp-+628111",
    "is_new": false
  },
  "error": null
}
```

### Error

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "UNTRUSTED_CONTEXT",
    "message": "Action requires trusted messaging session"
  }
}
```

## Error Codes

- UNTRUSTED_CONTEXT: Origin missing, unsupported provider, empty user_id
- PLUGIN_NOT_INITIALIZED: Plugin setup failed
- AUTHENTICATION_ERROR: Invalid credentials (401)
- AUTHORIZATION_ERROR: Access denied (403)
- VALIDATION_ERROR: Invalid input (400)
- NOT_FOUND_ERROR: Resource not found (404)
- SERVER_ERROR: LuwyHub Core error (5xx)
- TIMEOUT_ERROR: Request timeout
- CONNECTION_ERROR: Network error
- RESOLVE_FAILED: Unexpected error

## Security

- Identity from ctx.session.origin only (no external params)
- No secrets in response (private key, JWT, API token hidden)
- EdDSA assertion signing with 60s lifetime
- Read-only operation (no message sending, no state changes)

## Unit Tests

- test_resolve_identity_success: PASSED
- test_resolve_identity_telegram: PASSED
- test_resolve_identity_untrusted_context: PASSED
- test_resolve_identity_unsupported_provider: PASSED
- test_resolve_identity_missing_user_id: PASSED
- test_identity.py (8 tests): ALL PASSED

Total: 13/13 passed

## Configuration

No new environment variables. Uses existing:
- LUWYHUB_CORE_URL
- LUWYHUB_INTEGRATION_ID
- LUWYHUB_API_TOKEN
- LUWYHUB_PROVIDER
- LUWYHUB_ED25519_PRIVATE_KEY

## Deployment

```bash
python -m py_compile __init__.py
pytest tests/test_hermes_runtime.py::test_resolve_identity_success -xvs
hermes plugin reload luwyhub-adaptor
```

## Usage

```python
result = agent.call_tool("resolve_identity")

if result["success"]:
    user_id = result["data"]["user_id"]
    is_new = result["data"]["is_new"]
    print(f"Resolved: {user_id} (new: {is_new})")
else:
    print(f"Failed: {result['error']['code']}")
```

Version: 0.3.0 | Status: Complete | Tests: 13/13 passed

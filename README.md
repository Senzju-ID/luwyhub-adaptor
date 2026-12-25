# LuwyHub Adaptor - Hermes Plugin

Connect Hermes Agent to LuwyHub Core for identity resolution and messaging.

## Development

### Setup

```bash
uv sync
```

### Testing

```bash
uv run pytest
uv run ruff check .
```

### Validation

```bash
hermes plugins manifest ./
hermes plugins validate . --require-sdk
```

## Project Structure

- `__init__.py` - Root Hermes plugin entry point (`plugin`, setup/cleanup, 3 tools)
- `config.py` - Configuration and validation (`CoreConfig`)
- `services/` - Business logic, HTTP client, Ed25519 assertions, identity resolution, errors
  - `core_client.py` - Async HTTP client for LuwyHub Core
  - `assertion_service.py` - Ed25519 signed identity assertion builder
  - `identity_service.py` - Identity resolution service
  - `message_service.py` - Message operations service
  - `errors.py` - Client error hierarchy
- `tools/` - Tool adapter package
- `hooks/` - Lifecycle hook package
- `schemas/` - Schema definitions package
- `tests/` - Unit and runtime tests
- `plugin.yaml` - Hermes plugin manifest
- `pyproject.toml` - Project metadata and dependencies

## Phases

- Phase 1: Bootstrap (complete)
- Phase 2: Core HTTP Client
- Phase 3: Ed25519 Assertion Builder
- Phase 4: Identity Resolution
- Phase 5: Message Operations
- Phase 6: Hermes Plugin Integration
- Phase 7: Error Handling
- Phase 8: Testing
- Phase 9: Verification and Reporting

## Requirements

- Python >= 3.14
- hermes_sdk >= 0.1.0-beta
- Hermes Agent (target version TBD)
- LuwyHub Core running with API endpoints

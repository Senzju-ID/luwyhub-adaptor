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

- `src/luwyhub_adapter/` - Plugin source code
  - `plugin.py` - Main plugin entry point
  - `config.py` - Configuration and secrets (Phase 2+)
  - `client.py` - Core HTTP client (Phase 2+)
  - `identity.py` - Identity resolution (Phase 3+)
  - `message.py` - Message operations (Phase 4+)
  - `errors.py` - Error types (Phase 5+)
- `tests/` - Unit and integration tests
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

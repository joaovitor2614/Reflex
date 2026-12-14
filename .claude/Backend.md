# Backend (FastAPI + PostgreSQL)

Project-wide rules and MCP invariants are in @CLAUDE.md. Tool contracts are in section 7 of @docs/PoC_Agente_MCP_Inversao_Sismica.txt.

## Folder structure (`backend/`)

- `app/main.py` - FastAPI entry point
- `app/core/exceptions/` - custom exception classes and handlers
- `app/middlewares/` - middlewares
- `app/database/` - engine, session, migrations
- `app/settings/config.py` - environment variables (single place to read them)
- `app/routers/` - one sub-router per entity
- `app/services/` - business logic, one service class per entity
- `app/repositories/` - DB access, one repository per entity
- `app/models/` - SQLAlchemy models (`Mapped[...] = mapped_column(...)`)
- `app/schemas/` - Pydantic schemas (request payloads and responses)
- `app/utils/` - small utilities (security, etc.)
- `tests/` - mirrors the `app/` package paths

TODO: define where the MCP server and the inversion worker live, and where SEG-Y/LAS/horizon files and `*_ref` artifacts are stored (disk path, object store, or DB).

## Architecture

- Layers: Router -> Service -> Repository
- No DB calls in routers or services; only repositories touch the session
- No HTTP types (`Request`, `HTTPException`, status codes) in services
- Dependency injection via FastAPI `Depends()`
- Services take an `AsyncSession` through their repository, never create one

## Adding a new entity

1. `app/models/<name>.py` - SQLAlchemy model
2. `app/schemas/<name>.py` - Pydantic schemas
3. `app/repositories/<name>.py` - repository taking `AsyncSession`
4. `app/services/<name>.py` - service class using the repository
5. `app/routers/<name>.py` - sub-router, registered in `app/main.py`
6. `tests/` - tests mirroring the same paths

## Commands

Package manager is `uv`, Python 3.14. Run from `backend/`:

- Install: `uv sync`
- Run: `uv run uvicorn app.main:app --reload`
- Test: `uv run pytest -v`
- Lint and types: `uv run ruff check . && uv run mypy .`
- Whole stack in dev: `docker compose up --build` from the repo root

## Code rules

- Type annotations required (`mypy --strict`)
- No `Any` without a justification comment
- No `print()` in production code; use `loguru`
- Errors: raise the custom exceptions from `app/core/exceptions`; handlers translate them to HTTP responses. Never swallow exceptions silently
- Long-running work (inversion) runs as an async job, never inside a request handler

## MCP tools

- Signatures and names follow section 7 of the spec exactly
- Keep signatures simple and well typed (the local LLM is weak at complex tool calls)
- Tools return references and metadata, never binary data
- Every tool validates that `session_id` exists and that the resource belongs to it
- Each tool needs a test for the happy path, an invalid `session_id`, and the guardrail case

## Security

- All SQL through the SQLAlchemy ORM, no raw SQL strings
- All external input validated with Pydantic
- Secrets only via environment variables (`python-dotenv`), never hardcoded
- No passwords, tokens or well names/coordinates in logs

## Testing

- `pytest` with `@pytest.mark.asyncio` on async tests
- Tests must run against PostgreSQL (same dialect as production), not SQLite. TODO: define how (test container or dedicated test database)
- Inversion tests use the small reference volume, never full datasets

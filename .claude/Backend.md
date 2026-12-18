# Backend (FastAPI)

Project-wide rules are in @CLAUDE.md. Requirements are in @docs/ESPECIFICACAO_Agente_Amarracao_Poco_Sismica.md.

## Folder structure (`backend/`)

- `app/main.py` - FastAPI entry point
- `app/well_tie/` - scientific core: pure functions, numpy in and out
- `app/agent/` - LangGraph loop (`graph.py`), judge and limits (`session.py`), tools, LLM client
- `app/routers/`, `app/services/`, `app/schemas/`
- `app/repositories/` - file access under `DATA_DIR` (no database yet)
- `app/core/exceptions/`, `app/settings/` (`config.py` types, `loader.py` reads the environment)
- `scripts/` - `make_synthetic.py`, `baseline.py`
- Imports: `well_tie/io.py` parses and validates (LAS 2.0, checkshot, wavelet, SEG-Y index); `repositories/datasets.py` stores under `wells/`, `seismic/`, `wavelets/`. A SEG-Y is streamed to disk (413 above 2 GB) and indexed by its CDP_X/CDP_Y
- `data/` - generated dataset, not committed
- `tests/` - mirrors `app/`; `conftest.py` has the dataset fixture and `FakeChat`

## Architecture

- Layers: Router -> Service -> Repository
- No file access in routers or services; only repositories touch `DATA_DIR`
- No HTTP types in services, `well_tie` or `agent`
- Dependency injection via FastAPI `Depends()`
- Ids coming from requests are checked against listed names before building a path

## Commands

Package manager is `uv`, Python 3.14. Run from `backend/`:

- Install: `uv sync`
- Dataset: `uv run python -m scripts.make_synthetic`
- Run: `uv run uvicorn app.main:app --reload`
- Test: `uv run pytest -v`
- Lint and types: `uv run ruff check . && uv run ruff format --check . && uv run mypy .`
- Baseline tie: `uv run python -m scripts.baseline`

## Code rules

- Types (`Protocol`, `TypedDict`, type aliases, data classes, Pydantic models outside `app/schemas/`) go in the package's `config.py`, never in the file with the implementation
- Type annotations required (`mypy --strict`); no `Any` without a justification comment
- No `print()` in application code; use `loguru` (scripts may print)
- Raise the exceptions in `app/core/exceptions`; their message is shown to the user
- A tie runs in a background thread, never inside a request handler
- A run opens with `suggest_tie_range` and `set_tie_range`; every other tool (but `finish`) is refused until the range is set. The code computes the candidates (`well_tie/quality.py`: spikes, washouts, filled sections, weak seismic, ends of the synthetic) and validates the choice; thresholds are in `QualityConfig`. With no valid stretch the default window is used and a warning is emitted
- A top (`set_top`) is a pair (time on the synthetic, time on the seismic); it is a tie point written as two times and goes through the same keep/revert judgement
- The chat (`agent/chat.py`) has no tools and only reads the run's record; it never touches the tie
- A new tool needs: arguments in `agent/config.py`, entry in `agent/tools.py`, execution in `agent/session.py`, a test with `FakeChat`

## Security

- External input validated with Pydantic or an explicit parser
- Secrets only via environment variables
- No well names or coordinates sent anywhere outside the machine

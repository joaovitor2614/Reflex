# Reflex

Proof-of-concept platform: a geoscience web app (upload and manage SEG-Y, wells, horizons) plus an AI agent that orchestrates a post-stack seismic inversion pipeline through MCP tools.

Source of truth for scope, use cases, requirements and tool specs: @docs/PoC_Agente_MCP_Inversao_Sismica.txt (Portuguese). Do not duplicate it here; read it before changing behavior.

Domain-specific guides (read the one that matches your task):

- @.claude/Backend.md
- @.claude/Frontend.md

## Repo map

- `frontend/` - Vue 3 + TypeScript web app (Vite, Pinia)
- `backend/` - FastAPI app, PostgreSQL via SQLAlchemy
- MCP server - standalone, reusable artifact. TODO: decide location (inside `backend/` or its own package)
- Inversion worker - async jobs, separate from the request/response cycle. TODO: decide job runner
- `docker-compose.yml` - dev environment (`docker compose up --build`); frontend and backend share the Compose default network, the Vite proxy reaches the API at `http://backend:8000`
- `docs/` - specs and decisions

## Language

All code, comments, commit messages, identifiers and UI text in English. The spec in `docs/` stays in Portuguese.

## Invariants (do not break without asking)

1. Every MCP tool takes a `session_id`; access is scoped per session (no cross-session access).
2. No binary data (SEG-Y, cubes) goes through the MCP channel. Tools exchange references (`*_ref`, `job_id`) and metadata only.
3. Inversion is async: `start_inversion` -&gt; `get_inversion_status` -&gt; `get_inversion_result`. Never block the agent loop.
4. The pipeline is decomposed into atomic tools (validate, wavelet, low-freq model, inversion, QC, horizon map). Do not add a monolithic "run everything" tool.
5. Guardrails first: if data is invalid (e.g. horizon outside the volume), refuse and ask; never fabricate results.
6. The default LLM is local. Open standalone MCP mode is for the public F3 Netherlands dataset only, never proprietary data.
7. Reuse PyLops 
8. Out of scope for v1: pre-stack/elastic inversion, large volumes, enterprise auth, LLM training. Do not expand scope.

## Workflow

- Small, clear fix: implement directly.
- New feature, multi-file change or unclear impact: use Plan Mode first (explore, propose a plan, wait for approval).
- Every change needs a test and a passing lint/typecheck. Exact commands are in the domain guides.
- Delete code that becomes unused.
- If a decision is marked TODO, ask the user instead of choosing silently.

## Secrets

- Never commit `.env`. Commit `.env.example` (shape only, no real values).
- Real local values go in `.env.local` (gitignored).

## Keeping this file useful

When the agent repeats a mistake or a pattern proves right, add one line to the relevant guide. Keep this file under 100 lines.
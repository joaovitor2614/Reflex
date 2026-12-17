# Reflex

Proof-of-concept: an AI agent (local LLM, agentic loop) that ties a well to seismic data, with a web app that shows every step live.

Source of truth for scope, requirements and limits: @docs/ESPECIFICACAO_Agente_Amarracao_Poco_Sismica.md (Portuguese). Do not duplicate it here; read it before changing behavior.

Domain-specific guides (read the one that matches your task):

- @.claude/Backend.md
- @.claude/Frontend.md

## Repo map

- `frontend/` - Vue 3 + TypeScript app (Vite, Pinia, wellioviz log plot); design system in `DESIGN.md`
- `backend/` - FastAPI app
  - `app/well_tie/` - pure scientific core (no FastAPI, no LLM)
  - `app/agent/` - LangGraph harness; the model is served by LM Studio
  - `scripts/` - synthetic data generator and no-LLM baseline
- `docker-compose.yml` - dev environment (`docker compose up --build`); LM Studio runs on the host
- `docs/` - specification and plan

## Language

All code, comments, commit messages, identifiers and UI text in English. The spec in `docs/` stays in Portuguese.

## Invariants (do not break without asking)

1. No number in a tie comes from the model: it picks actions and arguments, code computes.
2. Guardrails and keep/revert decisions live in code (`app/agent/session.py`), never only in the prompt.
3. Quality is judged by correlation, lag, phase and velocity change together.
4. The agent never changes the user's chosen wavelet, curves or checkshot (it may rotate phase).
5. `data/truth/` is for tests only; the application never reads it.
6. The LLM is local. Do not send seismic or well data to external services.
7. Tools stay few, flat and well typed; the local model is weak at complex arguments.
8. Out of scope for v1: deviated wells, multi-well, pre-stack, auth, database, MCP. Real data is in scope; it is imported at runtime, and real files never enter the repo or its tests.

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
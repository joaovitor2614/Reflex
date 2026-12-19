![Reflex - an AI agent that ties wells to seismic data](frontend/src/assets/logo/reflex-a-tied-head-banner.svg)

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agent_loop-1C3C3C?logo=langchain&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-core-1C3C3C?logo=langchain&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)
![uv](https://img.shields.io/badge/uv-DE5FE9?logo=uv&logoColor=white)
![Vue.js](https://img.shields.io/badge/Vue.js-3-4FC08D?logo=vuedotjs&logoColor=white)
![Vuetify](https://img.shields.io/badge/Vuetify-4-1867C0?logo=vuetify&logoColor=white)
![Pinia](https://img.shields.io/badge/Pinia-F7D336?logo=pinia&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-24-5FA04E?logo=nodedotjs&logoColor=white)
![Vitest](https://img.shields.io/badge/Vitest-6E9F18?logo=vitest&logoColor=white)
![Cypress](https://img.shields.io/badge/Cypress-69D3A7?logo=cypress&logoColor=black)
![LM Studio](https://img.shields.io/badge/LM_Studio-local_LLM-5B5BD6)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)

An AI agent, driven by a local LLM, that ties a well to seismic data and shows every step in the browser.

> **Status: proof of concept.** Reflex is **not a production-ready AI agent**. It exists to demonstrate
> the agentic pattern (adjust, build the synthetic, compare, decide) applied to repetitive scientific
> work. There is no authentication, no database, no job queue and no guarantee about the quality of a
> tie: a geophysicist must always review the result. See the [known limits](#known-limits).

## Demo

Tying WELL-02 of the synthetic dataset with the checkshot `field`, the synthetic seismic and a 25 Hz
Ricker wavelet, then asking the chat about the result. The waits for the local model are sped up (5x
while the agent works, 20x while the chat thinks). The run ends with the correlation at 0.706, below the
0.80 target, and the interface reports that.

<video src="docs/demo/reflex-well-demo.mp4" controls muted width="100%"></video>

If the player does not load, [open the video](docs/demo/reflex-well-demo.mp4).

## What it does

Given a well (LAS 2.0, with DT and RHOB), a checkshot, a wavelet and a 3D post-stack seismic volume
(SEG-Y), the agent repeats a cycle: adjust the time-depth relationship, build the synthetic, compare it
with the seismic and decide the next step, until it reaches the target, stops improving or hits a limit.
The interface shows every action with its reason, the metrics before and after and the outcome (kept,
reverted or blocked). When the tie is done, a read-only chat explains what was done.

The split of work is the core of the project:

- **The model chooses actions and arguments.** No number in a tie comes from it.
- **The code computes** (correlation, lag, phase, velocity change) **and decides** whether to keep or
  revert each change, and it enforces the physical limits.

## How the agent works

The loop is a [LangGraph](https://langchain-ai.github.io/langgraph/) graph with two nodes, defined in
[`backend/app/agent/graph.py`](backend/app/agent/graph.py). The `model` node asks the LLM for a single
action. The `act` node runs it in `TieSession`, which applies the guardrails and the keep-or-revert rule
([`session.py`](backend/app/agent/session.py)).

```mermaid
flowchart TD
    start([START]) --> model
    model["<b>model</b><br/>LLM (LM Studio) picks<br/>one tool and a reason"]
    act["<b>act</b><br/>TieSession runs it, measures,<br/>keeps or reverts"]
    model --> act
    act -->|"no final status"| model
    act -->|"target met, no gain,<br/>limit, failures or user stop"| finish([END])
```

The diagram was written by hand from `graph.py`: the LangGraph conditional edge uses a function without
a destination map, so the automatic drawing (`get_graph().draw_mermaid()`) leaves out the `act → model`
loop.

**Tools** (few, flat and well typed, because the local model is weak at complex arguments):

| Tool | Effect |
|---|---|
| `suggest_tie_range`, `set_tie_range` | The code lists good stretches; the model picks one. Nothing else works before this |
| `suggest_bulk_shift`, `apply_bulk_shift` | Computes and applies the constant shift |
| `suggest_tie_points`, `apply_tie_point`, `set_top` | Stretches and squeezes locally, or ties one event to another |
| `rotate_phase` | Rotates the phase of the chosen wavelet (the agent never changes the well, curves, checkshot or wavelet) |
| `finish` | Stops when nothing else is worth trying |

**Guardrails** (current values in [`backend/app/agent/config.py`](backend/app/agent/config.py) and
[`well_tie/config.py`](backend/app/well_tie/config.py)): cumulative shift of ±100 ms; interval velocity
change of ±10%; target correlation ≥ 0.80 and lag ≤ 4 ms; at most 45 iterations and 40 turns; stop after
10 without gain; 3 invalid tool calls in a row end the run. A change that makes the result worse is
reverted by the code. When the target is not met, the agent says so.

## Requirements

- **Docker** with Compose (recommended), or **Python 3.14 + [uv](https://docs.astral.sh/uv/)** and **Node 24**
- **[LM Studio](https://lmstudio.ai/)** running on your own machine, with a model that supports *tool calling*

## Running the project

### 1. Start the model in LM Studio

The agent needs a local LLM served by LM Studio. Nothing leaves your machine.

1. In LM Studio, download and load a **Qwen model with tool support** (development used
   `qwen/qwen3.5-9b`), with a **context length of 8k or more**.
2. Open the *Developer* tab and **start the local server**. It must answer at
   **`http://localhost:1234/v1`** (LM Studio's default port).
3. Check it in the browser or with `curl http://localhost:1234/v1/models`: the loaded model must be listed.

With Docker Compose, the backend reaches LM Studio on the host through
`http://host.docker.internal:1234/v1` (already set in `docker-compose.yml`). To use another URL or model,
copy `backend/.env.example` to `backend/.env` and adjust it:

| Variable | Default | Use |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:1234/v1` | LM Studio server URL (Compose overrides it to reach the host) |
| `LLM_MODEL` | empty | Empty uses the model LM Studio reports (Qwen preferred) |
| `LLM_TIMEOUT_S` | `120` | Timeout of each call to the model |
| `DATA_DIR` | `backend/data` | Where wells, seismic and wavelets are stored |

### 2. Start the application

```bash
docker compose up --build
```

Open http://localhost:5173 (the backend is at http://localhost:8000). The top right corner shows the
detected model; if LM Studio is down, the interface warns you.
The synthetic dataset (3 wells and a 3D volume) is created on the first run, in `backend/data/`.
After changing dependencies, use `docker compose up --build -V`.

### Without Docker

```bash
cd backend && uv sync && uv run python -m scripts.make_synthetic && uv run uvicorn app.main:app --reload
cd frontend && npm install && npm run dev
```

Without Docker, the Vite dev server proxies to `http://localhost:8000` (variable `VITE_API_PROXY_TARGET`).

## Usage

1. Choose well, DT, RHOB, checkshot, seismic and wavelet, then click **Run tie**.
2. Follow the agent's steps, the tracks redrawn after each kept adjustment and the metrics.
3. When it finishes, ask the chat what was done (it only reads and explains; it never changes the tie) and
   use **Export** to download the tied checkshot, the tied logs (LAS) and the seismic trace (CSV or SEG-Y).

The sidebar items import your own data, with a progress bar:

| Import | Format |
|---|---|
| Well | LAS 2.0 with DT and RHOB; the X/Y in the header link the well to the seismic |
| Seismic | 3D post-stack SEG-Y, up to 2 GB |
| Checkshot | `.txt` or LAS; delimiter and lines to skip are configurable |
| Wavelet | Two columns (time, amplitude); delimiter and lines to skip are configurable |

Checkshot example (`.txt`):

```
MD_M      TWT_MS
350.00    331.2
550.00    512.7
```

Real data is imported at runtime and **never enters the repository** or its tests.

## Tests and lint

```bash
# backend
cd backend && uv run pytest -v
cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy .

# frontend
cd frontend && npm run lint && npm run type-check && npm run test:unit
cd frontend && npm run build-only && npm run test:e2e   # Cypress; build first, e2e serves dist/
```

## Layout

```
backend/
  app/well_tie/   scientific core (no FastAPI, no LLM): synthetic, correlation, import
  app/agent/      LangGraph graph, TieSession (judge and limits), tools, chat
  app/routers/    API (import, runs, SSE, export)
  scripts/        synthetic data generator and the no-LLM baseline
frontend/         Vue 3 + Vuetify; log plot with wellioviz
docs/             specification and plan (in Portuguese)
```

The no-LLM baseline (`uv run python -m scripts.baseline`) is the reference the agent's result is compared to.

## Known limits

- Proof of concept: no authentication, no database and **one run at a time**.
- Out of scope for v1: deviated wells, several wells at once, pre-stack data and coordinate system conversion.
- Quality depends on a small local model. It may pick poor actions or fail to answer in the chat; the code
  reverts what makes the tie worse, but **does not guarantee** that the target is met.
- A target that is not met is reported as such (for example, the correlation may stop below 0.80).
- Results do not replace the review of a geophysicist.

## Documentation

Specification and plan (in Portuguese) are in [docs/](docs/ESPECIFICACAO_Agente_Amarracao_Poco_Sismica.md).
Project rules are in [CLAUDE.md](CLAUDE.md) and [DESIGN.md](DESIGN.md).

# Frontend (Vue 3 + TypeScript)

Project-wide rules are in @CLAUDE.md. Use cases and requirements (especially UC-01, UC-02, RF-07) are in @docs/PoC_Agente_MCP_Inversao_Sismica.txt.

## Stack

- Vue 3 with Composition API (`<script setup lang="ts">`)
- TypeScript 5+
- Pinia for state
- Vite
- ESLint (flat config)
- vitest for unit/component tests, Cypress for end-to-end tests
- TODO: UI component library and map/chart library are not decided

## Folder structure (`frontend/`)

- `src/api/` - the only place that calls the backend
- `src/assets/`
- `src/components/`
- `src/constants/`
- `src/composables/` - reusable `useXxx` functions (use this name, not `hooks/`)
- `src/plugins/`
- `src/router/`
- `src/stores/` - Pinia stores
- `src/typings/`
- `src/utils/`
- `src/validation/`
- `src/tests/` - vitest tests
- `src/App.vue`, `src/main.ts`
- `cypress/` - e2e tests and `cypress.config.ts`
- `public/`, `index.html`, `vite.config.js`, `.dockerignore`

## What this app must show

- Session creation and upload of SEG-Y, LAS wells and horizons (UC-01)
- Agent chat plus a visible **trace** of tool calls and reasoning (RF-07). The trace is a core feature, not a debug panel
- Results: horizon maps and QC metrics (UC-02, UC-03)
- Progress of long-running jobs without blocking the UI (RF-04)

## Commands

TODO: confirm script names against `package.json` once it exists. Do not invent scripts.

- `npm run build` - production build
- `npm run typecheck` - type check
- `npm run lint` - ESLint
- `npm run test` - vitest (unit/component)
- Cypress e2e: TODO define the script
- `npm run dev` is allowed for manual checks; prefer tests as the main proof that a change works

## Development process

1. Implement the feature in the simplest, cleanest way
2. Add a simple, clean test
3. Remove old code that is no longer needed

## Testing rules

- All code changes need tests; they must pass before any commit
- Run the unit suite and lint/typecheck before every commit
- Never increase a timeout to make a test pass. The app must react immediately to state changes
- Use the constant `NORMAL_TIMEOUT = 100` (ms) for normal UI operations. TODO: create it in `src/constants/`
- No arbitrary waits (`cy.wait(ms)`); wait on aliases, assertions or network intercepts instead
- Mock the backend in component tests; use `cy.intercept` in e2e unless a test explicitly needs the real API

## Code rules

- No direct `fetch`/`axios` calls outside `src/api/`
- Pinia stores hold shared state only; component-local state stays in the component
- Validate user input in `src/validation/`
- UI text in English

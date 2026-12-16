# Frontend (Vue 3 + TypeScript)

Project-wide rules are in @CLAUDE.md. Use cases are in @docs/ESPECIFICACAO_Agente_Amarracao_Poco_Sismica.md.

## Stack

- Vue 3 with Composition API (`<script setup lang="ts">`)
- TypeScript 5+
- Pinia for state
- Vite
- ESLint (flat config)
- vitest for unit/component tests, Cypress for end-to-end tests
- Components: Vuetify 4, icons from `@mdi/js` (SVG, no CDN). Log plot: `wellioviz` (D3)

## Design system

Read `/DESIGN.md` before any UI work. Use only the semantic tokens in `src/assets/styles/tokens.css`; no hard-coded colors, sizes or durations in components.

## Vuetify

- Theme colors are read from `tokens.css` (`src/plugins/vuetify.ts`); never write a hex there
- Global look lives in `src/assets/styles/vuetify.css`; it is unlayered so it beats Vuetify's layers
- Component tests pass `createReflexVuetify()` in `global.plugins`; browser stubs are in `src/tests/setup.ts`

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
- `public/`, `index.html`, `vite.config.ts`, `Dockerfile`, `.dockerignore`

## What this app must show

- Selection of well, DT, RHOB, checkshot (with `.txt` import) and wavelet
- The agent's steps live (server-sent events): the trace is a core feature
- Log plot on a shared two-way time axis, with seismic and synthetic wiggle tracks
- Correlation, lag, phase, velocity change and downloads

## Log plot (`wellioviz` 0.0.34 quirks)

- Templates are built in `src/utils/tracks.ts`; `LogTrack.vue` is the only caller of the library
- Keep `header_sep_svg_or_not: 'yes'`: with `'no'` it throws after drawing
- Keep hover off: it uses an API removed from D3
- It draws at the exact size in the template: `LogTrack` measures itself and redraws on resize
- Its unused `npm` and `browserfy` dependencies are replaced by `vendor/empty-package` through `overrides`

## Commands

Package manager is `npm` (Node 24). Run from `frontend/`:

- `npm run dev` - Vite dev server (port 5173)
- After changing dependencies, Docker needs `docker compose up --build -V` (`-V` drops the old `node_modules` volume)
- `npm run build` - type check + production build
- `npm run type-check` - type check
- `npm run lint` - oxlint + ESLint (both auto-fix)
- `npm run test:unit` - vitest (unit/component)
- `npm run test:e2e` - Cypress e2e against a preview build
- Prefer tests as the main proof that a change works; `npm run dev` is fine for manual checks

## Backend calls

The browser always calls `/api/...`. The Vite dev server proxies `/api` to the backend and strips the prefix (`/api/health` -> `/health`). Target comes from `VITE_API_PROXY_TARGET` (`http://backend:8000` in Docker Compose, `http://localhost:8000` otherwise). No CORS setup is needed in dev.

## Development process

1. Implement the feature in the simplest, cleanest way
2. Add a simple, clean test
3. Remove old code that is no longer needed

## Testing rules

- All code changes need tests; they must pass before any commit
- Run the unit suite and lint/typecheck before every commit
- Never increase a timeout to make a test pass. The app must react immediately to state changes
- Use the constant `NORMAL_TIMEOUT = 100` (ms) from `src/constants/timeouts.ts` for normal UI operations
- No arbitrary waits (`cy.wait(ms)`); wait on aliases, assertions or network intercepts instead
- Mock the backend in component tests; use `cy.intercept` in e2e unless a test explicitly needs the real API

## Code rules

- No direct `fetch`/`axios` calls outside `src/api/`
- Pinia stores hold shared state only; component-local state stays in the component
- Validate user input in `src/validation/`
- UI text in English

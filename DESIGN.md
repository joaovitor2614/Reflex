# Reflex design system

Tokens: `frontend/src/assets/styles/tokens.css`. If a color, size or duration is not a token, do not use it; add the token here and there first.

## Product and audience

Reflex is an AI agent that ties wells to seismic data, one well at a time, and returns a time-depth relationship (TDR), a wavelet and quality metrics.

- **Seismic interpreters and geophysicists** judge whether a tie is trustworthy. They read traces, logs and depth/time axes all day.
- **Technical evaluators** (portfolio, interviews) need to see what the agent decided and why.

The interface has one job: let a person check the agent's work.

## Principles

1. **The plot is the product.** Data gets the space and the color; the surrounding UI stays quiet.
2. **One time axis.** Every track in a tie view shares the same vertical two-way time axis, running downward.
3. **Show the decision.** Each agent step says what changed and whether it was kept. Opening it shows why, and the metrics before and after.
4. **Never correlation alone.** Correlation is always shown with lag, phase and velocity change.
5. **Color is never the only signal.** Pair it with a label, a fill or a line style.

## Signature: the wiggle

The seismic trace is drawn as a wiggle with its positive lobes filled (variable area). The synthetic is an unfilled line beside it, on the same scale. Seismic is ink, synthetic is crimson, so they differ by both color and fill. Use this element as the product's mark; do not add decorative graphics.

## Color

Two tiers: `--palette-*` are raw values, used only inside `tokens.css`. Components use semantic tokens.

| Group | Tokens | Use |
|---|---|---|
| Surfaces | `--color-bg`, `--color-surface`, `--color-surface-sunken` | Page, panels and plots, inset areas |
| Text | `--color-text`, `--color-text-muted` | |
| Lines | `--color-border`, `--color-border-control` | Dividers; inputs and buttons |
| Action | `--color-action`, `-hover`, `--color-on-action`, `--color-selected`, `--color-focus` | Anything clickable or selected |
| Status | `--color-success`, `--color-warning`, `--color-danger` | UI messages only, always with text |
| Data | `--color-seismic`, `-synthetic`, `-residual`, `-wavelet`, `--color-log-*` | Plots only |
| Amplitude | `--colormap-amplitude-*` | Seismic sections, centered on zero |

- Do not use data colors for buttons, or status colors inside plots.
- State the polarity convention in every amplitude legend.
- Do not use `--color-border` as the only boundary of a control.
- Text and graphic contrast (WCAG AA) is enforced by `src/tests/tokens.spec.ts`.
- Theme follows the OS. `data-theme="light"` or `"dark"` on `<html>` forces it.

## Typography

One family, Archivo Variable, self-hosted (the app must work without third-party requests). Its width axis does the second job:

- `--font-width-normal`: interface text.
- `--font-width-track` (75%): track headers and axis labels, so narrow tracks fit real names such as "Acoustic impedance".

| Token | Use |
|---|---|
| `--font-size-xs` | Axis ticks |
| `--font-size-sm` | Interface default |
| `--font-size-md` | Panel titles |
| `--font-size-lg`, `-xl` | Page titles |
| `--font-size-2xl` | A headline metric, at most one per view |

Numbers use tabular figures. Always show units (ms, m, m/s, degrees). Sentence case everywhere; no all-caps labels. Keep prose under 80 characters per line.

## Space, shape, motion

- Spacing: `--space-*` (4px grid).
- Radius encodes hierarchy: plots 2px (data is not rounded off), controls 5px, overlays 10px.
- Shadow only on overlays. Panels are separated by borders, not floating cards.
- Motion only answers a user action or marks a new agent step: `--duration-fast` (100ms, matches `NORMAL_TIMEOUT`) or `--duration-medium`. Reduced motion sets both to 0.
- Breakpoints (CSS variables do not work in media queries): 768px and 1200px. Below 1200px the agent panel moves under the tracks; below 768px tracks scroll sideways.

## Layout

```
+--------------------------------------------------------------+
| Reflex   Session / Well F03-4                    Run tie     |
+--------------------------------------------------------------+
| Import >   | Agent: Testing time shift +12 ms (dashed line)  |
|  Well      | Correlation | Lag | Iterations | Without gain     |
|  SEG-Y     +--------------------------------+-----------------+
|  Checkshot | TWT | Sonic | Seismic | Synth. | Agent steps     |
|  Wavelet   |  |  |  \    |  )      |  |     | 2 Shift: kept   |
|            |  v  |  /    |  (      |  )     +-----------------+
|            |     |       |         |        | Ask about this  |
+------------+--------------------------------+-----------------+
| Correlation   Lag (ms)   Phase (deg)   Velocity change (%)   |
+--------------------------------------------------------------+
```

Left aligned. Numeric columns right aligned. From 1200px the sidebar is permanent and the view fills the window; below it the sidebar is a drawer opened from the header. The tracks take all remaining width and height.

The agent first chooses the tie range. From then on the range is painted behind every track (`--color-tie-range`) and the metrics count only inside it. Each top is a horizontal line across all tracks at its seismic time, in one of six colors (`--color-top-1` to `-6`, by the step that set it); the same color writes the step's title in the list, also when the top was undone (then without a line). A top being tested is dashed.

The plot shows the tie as soon as the selection is complete (the preview needs no run). While the agent tests a change, the candidate synthetic is drawn dashed over the current one; it disappears when the step is decided.

## Components

Implemented so far: sidebar (`AppSidebar`), import dialog (`ImportDialog`), controls (`TieControls`), tracks (`LogTrack`), agent status (`AgentStatus`), agent steps (`AgentSteps`), chat (`ChatPanel`), metrics (`MetricsBar`). Build the others when a feature needs them. Interactive ones have hover, focus-visible and disabled states.

| Component | Variants and states | Rules |
|---|---|---|
| Button | primary, secondary, quiet; loading | One primary per view. Label says the action: "Run tie" |
| Field | text, number, select, file; error | Visible label, unit beside the value, error says how to fix |
| Import dialog | idle, uploading, processing, rejected | Opened from the sidebar, one per file kind; says the accepted format and size; progress bar with a percentage, then "Indexing…" for SEG-Y; a rejection stays in the dialog with the line and the reason |
| Download | | Icon plus the file's name and format |
| Metric | value, change from previous | Always with unit; change shows a sign, not just color |
| Track | log, seismic, synthetic, wavelet, TDR | Header with name, unit and scale ends (none for wiggles); frame marks the limits; shared time axis |
| Agent status | thinking, chose, testing, ended | One sentence on what the agent is doing, with the Reflex mark; correlation and lag against the goal, iterations and stalled count; says "Goal not met" when it is not; states that the code computes the numbers |
| Chat | locked, ready, asking | Locked with the reason until the run finishes; the Reflex mark is the agent's avatar; example questions until the first one; read only |
| Tie range, top | range painted, top kept, top testing | Band and lines are positioned from the drawn time axis, never from fixed margins; the color is never the only cue: the step text names the times ("Top 2885 → 2889 ms") |
| Agent step | running, kept, reverted, blocked by limit, needs input | Ordered list (it is a real sequence); collapsed to title and status; expands to reason and metrics |
| Banner | info, warning, error | Text plus icon; no auto-dismiss for errors |
| Empty state | | Says what to do next: "Upload a well log to start" |

Agent step states: kept uses `--color-success`, reverted `--color-text-muted`, blocked `--color-warning`, failed `--color-danger`, each with its word written out.

## Accessibility

- WCAG 2.1 AA. Everything works with a keyboard; focus is always visible.
- Plots have a text summary (metrics and TDR table) for screen readers.
- Announce new agent steps with `aria-live="polite"`.

## Writing

English, plain verbs, the user's words ("tie", "wavelet", "time shift"), not internal names (`apply_bulk_shift`). If the agent cannot reach a good tie, say so and say why.

## Changing the system

The project owner approves changes. Add a token only when a second use appears or a plot needs it; delete unused ones. Record a breaking rename in the commit message.

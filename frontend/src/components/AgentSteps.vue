<script setup lang="ts">
import { nextTick, ref, useTemplateRef, watch } from 'vue'

import { METRICS } from '@/constants/metrics'
import type { Step } from '@/stores/tie'
import type { Metrics } from '@/typings/tie'
import { toolLabels } from '@/utils/agent'
import { topColor } from '@/utils/tops'

const props = defineProps<{ steps: Step[]; running: boolean; summary: string }>()

const list = useTemplateRef<HTMLDivElement>('list')
const open = ref<number[]>([])

watch(
  () => props.steps.length,
  async (length) => {
    if (!length) open.value = []
    await nextTick()
    if (list.value) list.value.scrollTop = list.value.scrollHeight
  },
)

const statusLabels = { kept: 'Kept', reverted: 'Reverted', blocked: 'Blocked by limit' }

const format = (metrics: Metrics, { key, digits, unit }: (typeof METRICS)[number]) =>
  `${metrics[key].toFixed(digits)}${unit}`

function title(step: Step): string {
  if (step.type === 'iteration') return `${step.number}. ${step.action}`
  if (step.type === 'tool') return toolLabels[step.name] ?? step.name
  if (step.type === 'range') {
    return `Tie range ${step.top_ms.toFixed(0)} to ${step.bottom_ms.toFixed(0)} ms`
  }
  return 'Warning'
}

/** A step that sets a top is written in the color of the top's line. */
const colorOf = (step: Step) =>
  step.type === 'iteration' && step.top ? topColor(step.top.iteration) : undefined
</script>

<template>
  <section class="steps" aria-label="Agent steps">
    <h2>Agent steps</h2>
    <p v-if="!steps.length" class="muted">
      {{ running ? 'Waiting for the model…' : 'Run a tie to see what the agent does.' }}
    </p>
    <div ref="list" class="list" aria-live="polite">
      <v-expansion-panels v-model="open" tag="ol" variant="accordion" multiple>
        <v-expansion-panel v-for="(step, index) in steps" :key="index" tag="li" data-testid="step">
          <v-expansion-panel-title>
            <span
              v-if="colorOf(step)"
              class="swatch"
              :style="{ background: colorOf(step) }"
              data-testid="step-swatch"
            />
            <span
              class="title"
              :class="{ blocked: step.type === 'warning' }"
              :style="{ color: colorOf(step) }"
            >
              {{ title(step) }}
            </span>
            <span v-if="step.type === 'iteration'" class="status" :class="step.status">
              {{ statusLabels[step.status] }}
            </span>
          </v-expansion-panel-title>
          <v-expansion-panel-text>
            <p v-if="step.type === 'warning'">{{ step.message }}</p>
            <template v-else-if="step.type === 'range'">
              <p>{{ step.reason }}</p>
              <p class="muted">The metrics are measured only inside this range.</p>
            </template>
            <p v-else>{{ step.reason }}</p>
            <template v-if="step.type === 'iteration'">
              <p class="muted">{{ step.message }}</p>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Metric</th>
                    <th scope="col">Before</th>
                    <th scope="col">After</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="metric in METRICS" :key="metric.key">
                    <th scope="row">{{ metric.label }}</th>
                    <td>{{ format(step.metrics_before, metric) }}</td>
                    <td>{{ format(step.metrics_after, metric) }}</td>
                  </tr>
                </tbody>
              </table>
            </template>
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>
    </div>
    <p v-if="running && steps.length" class="muted">Working…</p>
    <p v-if="summary" class="summary" data-testid="summary">{{ summary }}</p>
  </section>
</template>

<style scoped>
.steps {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

h2 {
  font-size: var(--font-size-md);
}

.list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

ol {
  list-style: none;
}

.v-expansion-panel-title {
  gap: var(--space-2);
  min-height: var(--size-control);
  padding: var(--space-2);
  font-size: var(--font-size-sm);
}

/* The list scrolls, so an outer focus ring would be clipped. */
.v-expansion-panel-title:focus-visible {
  outline-offset: calc(-1 * var(--focus-ring-width));
}

.v-expansion-panel-text :deep(.v-expansion-panel-text__wrapper) {
  padding: 0 var(--space-2) var(--space-3);
}

.title {
  flex: 1;
  font-weight: var(--font-weight-medium);
}

.status {
  font-size: var(--font-size-xs);
}

.swatch {
  flex: none;
  width: var(--size-top-line);
  height: 1em;
}

p {
  margin: var(--space-1) 0 0;
}

table {
  width: 100%;
  margin-top: var(--space-2);
  border-collapse: collapse;
  font-size: var(--font-size-xs);
}

th {
  font-weight: var(--font-weight-regular);
  text-align: left;
}

thead th {
  color: var(--color-text-muted);
}

td,
thead th:not(:first-child) {
  text-align: right;
}

.muted,
.reverted {
  color: var(--color-text-muted);
}

.kept {
  color: var(--color-success);
}

.blocked {
  color: var(--color-warning);
}

.summary {
  padding-top: var(--space-2);
  font-weight: var(--font-weight-medium);
}
</style>

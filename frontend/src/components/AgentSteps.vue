<script setup lang="ts">
import { nextTick, useTemplateRef, watch } from 'vue'

import type { Step } from '@/stores/tie'

const props = defineProps<{ steps: Step[]; running: boolean; summary: string }>()

const list = useTemplateRef<HTMLOListElement>('list')

watch(
  () => props.steps.length,
  async () => {
    await nextTick()
    if (list.value) list.value.scrollTop = list.value.scrollHeight
  },
)

const statusLabels = { kept: 'Kept', reverted: 'Reverted', blocked: 'Blocked by limit' }

const toolLabels: Record<string, string> = {
  suggest_bulk_shift: 'Looked for a time shift',
  suggest_tie_points: 'Looked for stretch and squeeze points',
}
</script>

<template>
  <section class="steps" aria-label="Agent steps">
    <h2>Agent steps</h2>
    <p v-if="!steps.length" class="muted">
      {{ running ? 'Waiting for the model…' : 'Run a tie to see what the agent does.' }}
    </p>
    <ol ref="list" aria-live="polite">
      <li v-for="(step, index) in steps" :key="index" data-testid="step">
        <template v-if="step.type === 'iteration'">
          <strong>{{ step.number }}. {{ step.action }}</strong>
          <p>{{ step.reason }}</p>
          <p>
            Correlation {{ step.metrics_before.correlation.toFixed(3) }} to
            {{ step.metrics_after.correlation.toFixed(3) }}.
            <span :class="step.status">{{ statusLabels[step.status] }}</span>
          </p>
          <p class="muted">{{ step.message }}</p>
        </template>
        <template v-else-if="step.type === 'tool'">
          <strong>{{ toolLabels[step.name] ?? step.name }}</strong>
          <p class="muted">{{ step.reason }}</p>
        </template>
        <p v-else class="blocked">{{ step.message }}</p>
      </li>
    </ol>
    <p v-if="running && steps.length" class="muted">Working…</p>
    <p v-if="summary" class="summary" data-testid="summary">{{ summary }}</p>
  </section>
</template>

<style scoped>
.steps {
  display: flex;
  flex-direction: column;
  min-height: 0;
  max-height: 45rem;
  padding: var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

h2 {
  font-size: var(--font-size-md);
}

ol {
  flex: 1;
  overflow-y: auto;
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  padding: var(--space-2) 0;
  border-bottom: var(--border-width) solid var(--color-border);
}

p {
  margin: var(--space-1) 0 0;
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

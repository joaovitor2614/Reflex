<script setup lang="ts">
import { computed } from 'vue'
import { mdiCheckCircleOutline } from '@mdi/js'

import AppLogo from '@/components/AppLogo.vue'
import type { Live } from '@/stores/tie'
import type { Goal, Metrics } from '@/typings/tie'
import { describeOutcome, describeProposal } from '@/utils/agent'

const props = defineProps<{
  goal: Goal
  metrics: Metrics | null
  live: Live | null
  running: boolean
  iteration: number
  stalled: number
  outcome: string
  range: [number, number] | null
}>()

const now = computed(() => {
  const { live } = props
  if (live?.phase === 'thinking') return 'Thinking about the next step…'
  if (live?.phase === 'proposing') {
    return `Chose: ${describeProposal(live.name, live.args)}. ${live.reason}`
  }
  if (live?.phase === 'testing') return `Testing: ${live.label}. The dashed line shows the result.`
  if (props.running) return 'Working…'
  return props.outcome ? describeOutcome(props.outcome).text : 'Ready'
})

const tone = computed(() => (props.running ? 'neutral' : describeOutcome(props.outcome).tone))

const correlation = computed(() => props.metrics?.correlation ?? 0)
const lag = computed(() => Math.abs(props.metrics?.lag_ms ?? 0))
const correlationMet = computed(() => correlation.value >= props.goal.target_correlation)
const lagMet = computed(() => lag.value <= props.goal.target_lag_ms)

const meters = computed<
  { key: string; label: string; text: string; value?: number; met: boolean }[]
>(() => [
  {
    key: 'range',
    label: 'Tie range',
    text: props.range
      ? `${props.range[0].toFixed(0)} to ${props.range[1].toFixed(0)} ms`
      : 'Not chosen yet',
    met: false,
  },
  {
    key: 'correlation',
    label: 'Correlation',
    text: `${correlation.value.toFixed(3)} of ${props.goal.target_correlation}`,
    value: Math.min(100, (correlation.value / props.goal.target_correlation) * 100),
    met: correlationMet.value,
  },
  {
    key: 'lag',
    label: 'Lag',
    text: `${lag.value.toFixed(0)} ms, goal ${props.goal.target_lag_ms} ms or less`,
    value: lagMet.value ? 100 : (props.goal.target_lag_ms / lag.value) * 100,
    met: lagMet.value,
  },
  {
    key: 'iterations',
    label: 'Iterations',
    text: `${props.iteration} of ${props.goal.max_iterations}`,
    value: (props.iteration / props.goal.max_iterations) * 100,
    met: false,
  },
  {
    key: 'stalled',
    label: 'Without gain',
    text: `${props.stalled} of ${props.goal.max_stalled}`,
    value: (props.stalled / props.goal.max_stalled) * 100,
    met: false,
  },
])
</script>

<template>
  <section class="status" aria-label="Agent status" data-testid="agent-status">
    <div class="now">
      <AppLogo class="logo" />
      <p class="text" :class="tone" aria-live="polite" data-testid="agent-now">{{ now }}</p>
      <p class="note">The model chooses the actions. The code computes every number.</p>
    </div>
    <dl class="meters">
      <div v-for="meter in meters" :key="meter.key" :data-testid="`meter-${meter.key}`">
        <dt>
          {{ meter.label }}
          <v-icon v-if="meter.met" :icon="mdiCheckCircleOutline" size="x-small" aria-label="met" />
        </dt>
        <dd>{{ meter.text }}</dd>
        <v-progress-linear
          v-if="meter.value !== undefined"
          :model-value="meter.value"
          height="4"
          :color="meter.met ? 'success' : 'primary'"
          aria-hidden="true"
        />
      </div>
    </dl>
  </section>
</template>

<style scoped>
.status {
  display: grid;
  gap: var(--space-3);
  padding: var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

.now {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.logo {
  width: var(--space-6);
  height: var(--space-6);
}

.text {
  flex: 1;
  margin: 0;
  min-width: 14rem;
  font-weight: var(--font-weight-medium);
}

.text.success {
  color: var(--color-success);
}

.text.warning {
  color: var(--color-warning);
}

.note {
  margin: 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.meters {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
  gap: var(--space-4);
  margin: 0;
}

dt {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

dd {
  margin: 0 0 var(--space-1);
  font-size: var(--font-size-sm);
}
</style>

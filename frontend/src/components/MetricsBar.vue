<script setup lang="ts">
import { computed } from 'vue'

import { exportUrl } from '@/api/tie'
import type { Metrics } from '@/typings/tie'

const props = defineProps<{ metrics: Metrics; initial: Metrics; downloadRunId: string | null }>()

const signed = (value: number, digits: number) => `${value > 0 ? '+' : ''}${value.toFixed(digits)}`

const items = computed(() =>
  [
    ['Correlation', 'correlation', 3, ''],
    ['Lag', 'lag_ms', 0, ' ms'],
    ['Residual phase', 'phase_deg', 0, '°'],
    ['Velocity change', 'velocity_change_pct', 1, '%'],
    ['NRMS', 'nrms', 0, '%'],
  ].map(([label, key, digits, unit]) => {
    const name = key as keyof Metrics
    return {
      label: label as string,
      key: name,
      value: `${props.metrics[name].toFixed(digits as number)}${unit}`,
      change: `${signed(props.metrics[name] - props.initial[name], digits as number)}${unit}`,
    }
  }),
)

const files = [
  ['checkshot_tied.txt', 'Tied checkshot'],
  ['logs_tied.las', 'Tied logs (LAS)'],
  ['seismic_trace.csv', 'Trace (CSV)'],
  ['seismic_trace.sgy', 'Trace (SEG-Y)'],
] as const
</script>

<template>
  <footer class="bar">
    <dl>
      <div v-for="item in items" :key="item.key">
        <dt>{{ item.label }}</dt>
        <dd :data-testid="item.key">{{ item.value }}</dd>
        <dd class="change">{{ item.change }} from start</dd>
      </div>
    </dl>
    <nav v-if="downloadRunId" aria-label="Downloads">
      <a v-for="[name, label] in files" :key="name" :href="exportUrl(downloadRunId, name)" download>
        {{ label }}
      </a>
    </nav>
  </footer>
</template>

<style scoped>
.bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

dl {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-8);
  margin: 0;
}

dt,
.change {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

dd {
  margin: 0;
}

dd:not(.change) {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-strong);
}

nav {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}
</style>

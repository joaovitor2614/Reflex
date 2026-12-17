<script setup lang="ts">
import { computed, ref } from 'vue'
import { mdiTrayArrowDown } from '@mdi/js'

import ExportDialog from '@/components/ExportDialog.vue'
import { METRICS } from '@/constants/metrics'
import type { Metrics } from '@/typings/tie'

const props = defineProps<{ metrics: Metrics; initial: Metrics; downloadRunId: string | null }>()

const signed = (value: number, digits: number) => `${value > 0 ? '+' : ''}${value.toFixed(digits)}`

const items = computed(() =>
  METRICS.map(({ key, label, digits, unit }) => ({
    key,
    label,
    value: `${props.metrics[key].toFixed(digits)}${unit}`,
    change: `${signed(props.metrics[key] - props.initial[key], digits)}${unit}`,
  })),
)

const exporting = ref(false)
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
    <template v-if="downloadRunId">
      <v-btn :prepend-icon="mdiTrayArrowDown" data-testid="export-open" @click="exporting = true">
        Export
      </v-btn>
      <ExportDialog v-model="exporting" :run-id="downloadRunId" />
    </template>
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
</style>

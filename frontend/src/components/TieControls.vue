<script setup lang="ts">
import { useTieStore } from '@/stores/tie'

const tie = useTieStore()

async function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) await tie.importCheckshot(file)
  input.value = ''
}
</script>

<template>
  <form class="controls" @submit.prevent="tie.run()">
    <label>
      Well
      <select
        data-testid="well"
        :value="tie.selection.well_id"
        :disabled="tie.state === 'running'"
        @change="tie.selectWell(($event.target as HTMLSelectElement).value)"
      >
        <option v-for="id in tie.wells" :key="id">{{ id }}</option>
      </select>
    </label>
    <label>
      Sonic (DT)
      <select v-model="tie.selection.dt_curve" data-testid="dt">
        <option v-for="name in tie.well?.dt_curves" :key="name">{{ name }}</option>
      </select>
    </label>
    <label>
      Density (RHOB)
      <select v-model="tie.selection.rhob_curve" data-testid="rhob">
        <option v-for="name in tie.well?.rhob_curves" :key="name">{{ name }}</option>
      </select>
    </label>
    <label>
      Checkshot
      <select v-model="tie.selection.checkshot_id" data-testid="checkshot">
        <option v-for="id in tie.well?.checkshots" :key="id">{{ id }}</option>
      </select>
    </label>
    <label class="file">
      Import checkshot (.txt)
      <input type="file" accept=".txt" data-testid="checkshot-file" @change="onFile" />
    </label>
    <label>
      Wavelet
      <select v-model="tie.selection.wavelet_id" data-testid="wavelet">
        <option v-for="w in tie.wavelets" :key="w.id" :value="w.id">{{ w.name }}</option>
      </select>
    </label>
    <button type="submit" class="primary" :disabled="!tie.ready">Run tie</button>
    <button type="button" :disabled="tie.state !== 'running'" @click="tie.stop()">Stop</button>
  </form>
</template>

<style scoped>
.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--space-3);
}

label {
  display: grid;
  gap: var(--space-1);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-muted);
}

select,
button,
input {
  height: var(--size-control);
  border: var(--border-width) solid var(--color-border-control);
  border-radius: var(--radius-control);
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
  font-size: var(--font-size-sm);
}

.file input {
  max-width: 13rem;
  border: 0;
  background: none;
}

button {
  padding: 0 var(--space-4);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
}

button.primary {
  border-color: var(--color-action);
  background: var(--color-action);
  color: var(--color-on-action);
}

button:disabled {
  opacity: 0.5;
  cursor: default;
}
</style>

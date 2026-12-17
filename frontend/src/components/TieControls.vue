<script setup lang="ts">
import { computed } from 'vue'

import { useTieStore } from '@/stores/tie'

const tie = useTieStore()
const running = computed(() => tie.state === 'running')
</script>

<template>
  <form class="controls" @submit.prevent="tie.run()">
    <v-select
      class="field"
      data-testid="well"
      label="Well"
      :items="tie.wells"
      :model-value="tie.selection.well_id"
      :disabled="running"
      @update:model-value="tie.selectWell"
    />
    <v-select
      v-model="tie.selection.dt_curve"
      class="field"
      data-testid="dt"
      label="Sonic (DT)"
      :items="tie.well?.dt_curves ?? []"
      :disabled="running"
    />
    <v-select
      v-model="tie.selection.rhob_curve"
      class="field"
      data-testid="rhob"
      label="Density (RHOB)"
      :items="tie.well?.rhob_curves ?? []"
      :disabled="running"
    />
    <v-select
      v-model="tie.selection.checkshot_id"
      class="field"
      data-testid="checkshot"
      label="Checkshot"
      :items="tie.well?.checkshots ?? []"
      :disabled="running"
    />
    <v-select
      v-model="tie.selection.seismic_id"
      class="field"
      data-testid="seismic"
      label="Seismic"
      :items="tie.seismic"
      :disabled="running"
    />
    <v-select
      v-model="tie.selection.wavelet_id"
      class="field"
      data-testid="wavelet"
      label="Wavelet"
      item-title="name"
      item-value="id"
      :items="tie.wavelets"
      :disabled="running"
    />
    <v-btn type="submit" variant="flat" color="primary" :disabled="!tie.ready">Run tie</v-btn>
    <v-btn :disabled="!running" @click="tie.stop()">Stop</v-btn>
  </form>
</template>

<style scoped>
.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.field {
  flex: 0 1 11rem;
  min-width: 9rem;
}
</style>

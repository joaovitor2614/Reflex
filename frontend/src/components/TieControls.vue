<script setup lang="ts">
import { useTemplateRef } from 'vue'
import { mdiUpload } from '@mdi/js'

import { useTieStore } from '@/stores/tie'

const tie = useTieStore()
const fileInput = useTemplateRef<HTMLInputElement>('fileInput')

async function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) await tie.importCheckshot(file)
  input.value = ''
}
</script>

<template>
  <form class="controls" @submit.prevent="tie.run()">
    <v-select
      class="field"
      data-testid="well"
      label="Well"
      :items="tie.wells"
      :model-value="tie.selection.well_id"
      :disabled="tie.state === 'running'"
      @update:model-value="tie.selectWell"
    />
    <v-select
      v-model="tie.selection.dt_curve"
      class="field"
      data-testid="dt"
      label="Sonic (DT)"
      :items="tie.well?.dt_curves ?? []"
    />
    <v-select
      v-model="tie.selection.rhob_curve"
      class="field"
      data-testid="rhob"
      label="Density (RHOB)"
      :items="tie.well?.rhob_curves ?? []"
    />
    <div class="checkshot">
      <v-select
        v-model="tie.selection.checkshot_id"
        class="field"
        data-testid="checkshot"
        label="Checkshot"
        :items="tie.well?.checkshots ?? []"
      />
      <v-btn
        class="upload"
        aria-label="Import checkshot (.txt)"
        :icon="mdiUpload"
        @click="fileInput?.click()"
      />
      <v-tooltip activator=".upload" location="bottom" text="Import checkshot (.txt)" />
      <input
        ref="fileInput"
        type="file"
        accept=".txt"
        data-testid="checkshot-file"
        hidden
        @change="onFile"
      />
    </div>
    <v-select
      v-model="tie.selection.wavelet_id"
      class="field"
      data-testid="wavelet"
      label="Wavelet"
      item-title="name"
      item-value="id"
      :items="tie.wavelets"
    />
    <v-btn type="submit" variant="flat" color="primary" :disabled="!tie.ready">Run tie</v-btn>
    <v-btn :disabled="tie.state !== 'running'" @click="tie.stop()">Stop</v-btn>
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

.checkshot {
  display: flex;
  gap: var(--space-1);
}

.checkshot .field {
  width: 11rem;
}

.upload {
  width: var(--size-control);
  height: var(--size-control);
}
</style>

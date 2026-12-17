<script setup lang="ts">
import { mdiChartLine, mdiChartTimelineVariant, mdiFileExcelOutline, mdiWaveform } from '@mdi/js'

import { exportUrl } from '@/api/tie'

defineProps<{ runId: string }>()
const open = defineModel<boolean>({ default: false })

const files = [
  { name: 'checkshot_tied.txt', label: 'Tied checkshot', icon: mdiChartTimelineVariant },
  { name: 'logs_tied.las', label: 'Tied logs (LAS)', icon: mdiChartLine },
  { name: 'seismic_trace.csv', label: 'Trace (CSV)', icon: mdiFileExcelOutline },
  { name: 'seismic_trace.sgy', label: 'Trace (SEG-Y)', icon: mdiWaveform },
]
</script>

<template>
  <v-dialog v-model="open" max-width="26rem">
    <v-card data-testid="export-dialog" title="Export the tie">
      <v-list>
        <v-list-item
          v-for="file in files"
          :key="file.name"
          :href="exportUrl(runId, file.name)"
          :prepend-icon="file.icon"
          :title="file.label"
          :subtitle="file.name"
          download
        />
      </v-list>
      <v-card-actions>
        <v-spacer />
        <v-btn @click="open = false">Close</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

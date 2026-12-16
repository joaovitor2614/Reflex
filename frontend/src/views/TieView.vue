<script setup lang="ts">
import { computed, onMounted } from 'vue'

import AgentSteps from '@/components/AgentSteps.vue'
import LogTrack from '@/components/LogTrack.vue'
import MetricsBar from '@/components/MetricsBar.vue'
import TieControls from '@/components/TieControls.vue'
import { useTieStore } from '@/stores/tie'
import { buildTracks } from '@/utils/tracks'

const tie = useTieStore()

const tracks = computed(() =>
  tie.view && tie.initialView ? buildTracks(tie.view, tie.initialView) : [],
)

onMounted(() => tie.load())
</script>

<template>
  <header>
    <h1>Reflex</h1>
    <p v-if="tie.llm" class="llm" :class="{ off: !tie.llm.ready }" data-testid="llm-status">
      {{ tie.llm.ready ? `Model: ${tie.llm.model}` : tie.llm.message }}
    </p>
  </header>
  <main>
    <TieControls />
    <p v-if="tie.error" class="error" role="alert">{{ tie.error }}</p>
    <div class="work">
      <div class="plot" data-testid="logplot">
        <p v-if="!tracks.length" class="empty">
          Choose a well, its curves, a checkshot and a wavelet, then run the tie.
        </p>
        <LogTrack
          v-for="(track, index) in tracks"
          :key="track.id"
          :track="track"
          :show-axis="index === 0"
          :data-testid="`track-${track.id}`"
        />
      </div>
      <AgentSteps :steps="tie.steps" :running="tie.state === 'running'" :summary="tie.summary" />
    </div>
    <MetricsBar
      v-if="tie.view && tie.initialView"
      :metrics="tie.view.metrics"
      :initial="tie.initialView.metrics"
      :download-run-id="tie.state === 'finished' ? tie.runId : null"
    />
  </main>
</template>

<style scoped>
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  height: var(--size-header);
  padding: 0 var(--space-6);
  border-bottom: var(--border-width) solid var(--color-border);
  background: var(--color-surface);
}

h1 {
  margin: 0;
  font-size: var(--font-size-lg);
}

.llm {
  color: var(--color-text-muted);
}

.llm.off,
.error {
  color: var(--color-danger);
}

main {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-4);
}

.work {
  display: grid;
  grid-template-columns: minmax(0, 1fr) var(--size-agent-panel);
  gap: var(--space-4);
}

.plot {
  display: flex;
  overflow-x: auto;
  align-items: start;
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

.empty {
  padding: 0 var(--space-4);
  color: var(--color-text-muted);
}

@media (max-width: 1200px) {
  .work {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>

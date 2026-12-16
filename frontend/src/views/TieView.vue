<script setup lang="ts">
import { computed, onMounted } from 'vue'

import AgentSteps from '@/components/AgentSteps.vue'
import AppLogo from '@/components/AppLogo.vue'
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
  <div class="screen">
    <header>
      <div class="brand">
        <AppLogo />
        <h1>Reflex</h1>
      </div>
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
          <div v-else class="tracks">
            <LogTrack
              v-for="(track, index) in tracks"
              :key="track.id"
              :track="track"
              :show-axis="index === 0"
              :data-testid="`track-${track.id}`"
            />
          </div>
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
  </div>
</template>

<style scoped>
/* One screen: the plot takes whatever the controls and metrics leave. */
.screen {
  display: flex;
  flex-direction: column;
  height: max(100dvh, var(--size-plot-min) + 14rem);
}

header {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  height: var(--size-header);
  padding: 0 var(--space-6);
  border-bottom: var(--border-width) solid var(--color-border);
  background: var(--color-surface);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--space-2);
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
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--space-4);
  min-height: 0;
}

.work {
  display: grid;
  flex: 1;
  grid-template-columns: minmax(0, 1fr) var(--size-agent-panel);
  grid-template-rows: minmax(0, 1fr);
  gap: var(--space-4);
  min-height: 0;
}

.plot {
  position: relative;
  min-height: 0;
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

.tracks {
  position: absolute;
  inset: 0;
  display: flex;
  overflow-x: auto;
  overflow-y: hidden;
}

.empty {
  display: grid;
  height: 100%;
  place-content: center;
  padding: 0 var(--space-4);
  color: var(--color-text-muted);
  text-align: center;
}

@media (max-width: 1200px) {
  .screen {
    height: auto;
  }

  .work {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: var(--size-plot-min) minmax(0, var(--size-plot-min));
  }
}
</style>

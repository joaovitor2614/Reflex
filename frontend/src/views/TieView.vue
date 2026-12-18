<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { mdiMenu } from '@mdi/js'
import { useDisplay } from 'vuetify'

import AgentSteps from '@/components/AgentSteps.vue'
import AppLogo from '@/components/AppLogo.vue'
import AgentStatus from '@/components/AgentStatus.vue'
import ChatPanel from '@/components/ChatPanel.vue'
import AppSidebar from '@/components/AppSidebar.vue'
import ImportDialog from '@/components/ImportDialog.vue'
import LogTrack from '@/components/LogTrack.vue'
import MetricsBar from '@/components/MetricsBar.vue'
import TieControls from '@/components/TieControls.vue'
import { useTieStore } from '@/stores/tie'
import type { ImportKind } from '@/typings/tie'
import { buildOverlay } from '@/utils/tops'
import { buildTracks } from '@/utils/tracks'

const tie = useTieStore()
const display = useDisplay()
const menu = ref(display.lgAndUp.value)
const importing = ref<ImportKind | null>(null)

const tracks = computed(() =>
  tie.view && tie.initialView ? buildTracks(tie.view, tie.initialView, tie.candidate) : [],
)

const overlay = computed(() => buildOverlay(tie.range, tie.view, tie.candidate))

onMounted(() => tie.load())
</script>

<template>
  <AppSidebar v-model="menu" :permanent="display.lgAndUp.value" @import="importing = $event" />
  <ImportDialog :kind="importing" @close="importing = null" />
  <v-main>
    <div class="screen">
      <header>
        <div class="brand">
          <v-btn
            variant="text"
            :icon="mdiMenu"
            aria-label="Toggle the menu"
            data-testid="menu-toggle"
            @click="menu = !menu"
          />
          <AppLogo />
          <h1>Reflex</h1>
        </div>
        <p v-if="tie.llm" class="llm" :class="{ off: !tie.llm.ready }" data-testid="llm-status">
          {{ tie.llm.ready ? `Model: ${tie.llm.model}` : tie.llm.message }}
        </p>
      </header>
      <div class="content">
        <TieControls />
        <p v-if="tie.error" class="error" role="alert">{{ tie.error }}</p>
        <AgentStatus
          v-if="tie.goal"
          :goal="tie.goal"
          :metrics="tie.view?.metrics ?? null"
          :live="tie.live"
          :running="tie.state === 'running'"
          :iteration="tie.progress.iteration"
          :stalled="tie.progress.stalled"
          :outcome="tie.outcome"
          :range="tie.range"
        />
        <div class="work">
          <div class="plot" data-testid="logplot">
            <p v-if="!tracks.length" class="empty">
              Import or choose a well, a seismic volume, a checkshot and a wavelet to see the tie.
            </p>
            <div v-else class="tracks">
              <LogTrack
                v-for="(track, index) in tracks"
                :key="track.id"
                :track="track"
                :show-axis="index === 0"
                :overlay="overlay"
                :data-testid="`track-${track.id}`"
              />
            </div>
          </div>
          <div class="side">
            <AgentSteps
              :steps="tie.steps"
              :running="tie.state === 'running'"
              :summary="tie.summary"
            />
            <ChatPanel
              :messages="tie.chat"
              :enabled="tie.state === 'finished'"
              :asking="tie.asking"
              @ask="tie.ask"
            />
          </div>
        </div>
        <MetricsBar
          v-if="tie.view && tie.initialView"
          :metrics="tie.view.metrics"
          :initial="tie.initialView.metrics"
          :download-run-id="tie.state === 'finished' ? tie.runId : null"
        />
      </div>
    </div>
  </v-main>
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

/* The page's own padding; the layout's `v-main` keeps its own for the sidebar. */
.content {
  display: flex;
  flex: 1;
  padding: var(--space-6);
  flex-direction: column;
  gap: var(--space-4);
  min-width: 0;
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

.side {
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto;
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
    grid-template-rows: var(--size-plot-min) auto;
  }

  .side {
    grid-template-rows: var(--size-plot-min) auto;
  }
}
</style>

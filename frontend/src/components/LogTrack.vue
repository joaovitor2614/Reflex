<script setup lang="ts">
import { onMounted, useId, useTemplateRef, watch } from 'vue'
import { select } from 'd3'
import wellioviz from 'wellioviz'

import { toTemplate, type Track } from '@/utils/tracks'

const props = defineProps<{ track: Track; showAxis?: boolean }>()

const elementId = `track-${useId().replace(/[^\w-]/g, '')}`
const root = useTemplateRef<HTMLDivElement>('root')

function draw() {
  if (!root.value || props.track.data.length < 3) return
  wellioviz.curveBox(toTemplate(props.track, elementId, props.showAxis ?? false))
  // wellioviz only draws vertical gridlines, so extend the time ticks across the track.
  const svg = select(root.value).select('svg.components')
  const width = Number(svg.attr('width'))
  svg
    .selectAll('.tick line')
    .attr('x1', 0)
    .attr('x2', width)
    .attr('stroke', 'var(--color-track-grid-major)')
  svg.selectAll('.tick').lower()
}

onMounted(draw)
watch(() => props.track, draw)
</script>

<template>
  <figure class="track">
    <figcaption :class="{ offset: showAxis }">{{ track.title }}</figcaption>
    <div :id="elementId" ref="root" class="plot" :class="{ axis: showAxis }" />
  </figure>
</template>

<style scoped>
.track {
  margin: 0;
  border-right: var(--border-width) solid var(--color-border);
  background: var(--color-surface-sunken);
}

figcaption {
  padding: var(--space-2);
  background: var(--color-surface);
  border-bottom: var(--border-width) solid var(--color-border);
  font-stretch: var(--font-width-track);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  white-space: nowrap;
}

figcaption.offset {
  padding-left: var(--space-12);
}

.plot :deep(svg) {
  display: block;
}

/* The caption replaces the wellioviz header, and its scroll wrapper is not needed. */
.plot :deep(svg.header) {
  display: none;
}

.plot :deep(.component_inner) {
  position: static !important;
}

/* The caption replaces the axis title wellioviz adds. */
.plot :deep(svg text:not(.tick text)) {
  display: none;
}

.plot :deep(.domain) {
  display: none;
}

.plot:not(.axis) :deep(.tick text) {
  display: none;
}

.plot :deep(.tick text) {
  fill: var(--color-text-muted);
  font-family: var(--font-sans);
  font-size: var(--font-size-xs);
}
</style>

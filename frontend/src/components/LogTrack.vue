<script setup lang="ts">
import { computed, ref, useId, useTemplateRef, watch } from 'vue'
import { select } from 'd3'
import wellioviz from 'wellioviz'

import { useElementSize } from '@/composables/useElementSize'
import { AXIS_WIDTH, TRACK_MARGIN, TRACK_MIN_WIDTH } from '@/constants/plot'
import { toTemplate, type Track } from '@/utils/tracks'
import { fitTimeScale, overlayGeometry, type Overlay, type TimeScale } from '@/utils/tops'

const props = defineProps<{ track: Track; showAxis?: boolean; overlay?: Overlay }>()

const elementId = `track-${useId().replace(/[^\w-]/g, '')}`
const area = useTemplateRef<HTMLDivElement>('area')
const root = useTemplateRef<HTMLDivElement>('root')
const size = useElementSize(area)

const axisWidth = computed(() => (props.showAxis ? AXIS_WIDTH : 0))
const left = computed(() => (props.showAxis ? AXIS_WIDTH : TRACK_MARGIN.left))
const format = (value: number) => String(Number(value.toFixed(2)))

/** Read back from the drawing, since wellioviz adds margins of its own to the time axis. */
const scale = ref<TimeScale | null>(null)
const geometry = computed(() =>
  overlayGeometry(props.overlay ?? { range: null, lines: [] }, scale.value, props.track.timeExtent),
)

/** Time axis ticks as (value, y in pixels). Their transform is `translate(0,y)`. */
function readTicks(nodes: SVGGElement[]) {
  return nodes.flatMap((node) => {
    const match = /translate\(\s*[^,\s)]+[\s,]+([^)\s]+)\s*\)/.exec(
      node.getAttribute('transform') ?? '',
    )
    const value = Number((select(node).datum() as unknown) ?? NaN)
    return match && Number.isFinite(value) ? [{ value, y: Number(match[1]) }] : []
  })
}

function draw() {
  if (!root.value || !size.value.width || props.track.data.length < 3) return
  wellioviz.curveBox(toTemplate(props.track, elementId, props.showAxis ?? false, size.value))
  // wellioviz only draws vertical gridlines, so extend the time ticks across the track.
  const svg = select(root.value).select('svg.components')
  const width = Number(svg.attr('width'))
  svg
    .selectAll('.tick line')
    .attr('x1', 0)
    .attr('x2', width)
    .attr('stroke', 'var(--color-track-grid-major)')
  svg.selectAll('.tick').lower()
  scale.value = fitTimeScale(readTicks(svg.selectAll<SVGGElement, number>('.tick').nodes()))
}

watch([() => props.track, size], draw, { flush: 'post' })
</script>

<template>
  <figure
    class="track"
    :style="{
      flex: `${track.weight} 1 ${axisWidth}px`,
      minWidth: `${TRACK_MIN_WIDTH + axisWidth}px`,
    }"
  >
    <figcaption :style="{ paddingLeft: `${left}px`, paddingRight: `${TRACK_MARGIN.right}px` }">
      <span class="title" :style="{ color: track.color }">{{ track.title }}</span>
      <span class="limits" data-testid="limits">
        <template v-if="track.limits">
          <span>{{ format(track.limits[0]) }}</span>
          <span>{{ format(track.limits[1]) }}</span>
        </template>
      </span>
    </figcaption>
    <div ref="area" class="area">
      <div :id="elementId" ref="root" class="plot" :class="{ axis: showAxis }" />
      <div
        class="frame"
        :style="{
          top: `${TRACK_MARGIN.top}px`,
          right: `${TRACK_MARGIN.right}px`,
          bottom: `${TRACK_MARGIN.bottom}px`,
          left: `${left}px`,
        }"
      />
      <div class="overlay">
        <div
          v-if="geometry.band"
          class="band"
          :style="{ top: `${geometry.band.top}px`, height: `${geometry.band.height}px` }"
          data-testid="tie-range"
        />
        <div
          v-for="line in geometry.lines"
          :key="line.key"
          class="top-line"
          :class="{ dashed: line.dashed }"
          :style="{ top: `${line.top}px`, color: line.color }"
          data-testid="top-line"
        />
      </div>
    </div>
  </figure>
</template>

<style scoped>
.track {
  display: flex;
  flex-direction: column;
  margin: 0;
  border-right: var(--border-width) solid var(--color-border);
  background: var(--color-surface);
}

figcaption {
  padding-block: var(--space-1);
  border-bottom: var(--border-width) solid var(--color-border);
  font-stretch: var(--font-width-track);
  font-size: var(--font-size-xs);
  white-space: nowrap;
}

.title {
  display: block;
  overflow: hidden;
  font-weight: var(--font-weight-medium);
  text-overflow: ellipsis;
}

.limits {
  display: flex;
  justify-content: space-between;
  min-height: 1lh;
  color: var(--color-text-muted);
}

.area {
  position: relative;
  flex: 1;
  min-height: 0;
}

/* Out of flow, so the drawing never drives the size it is measured from. */
.plot {
  position: absolute;
  inset: 0;
  overflow: hidden;
}

.frame {
  position: absolute;
  border: var(--border-width) solid var(--color-track-grid-major);
  pointer-events: none;
}

.overlay {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.band {
  position: absolute;
  right: 0;
  left: 0;
  background: var(--color-tie-range);
}

.top-line {
  position: absolute;
  right: 0;
  left: 0;
  border-top: var(--size-top-line) solid currentColor;
}

.top-line.dashed {
  border-top-style: dashed;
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

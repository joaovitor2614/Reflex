<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { mdiAlertCircleOutline, mdiFileUploadOutline } from '@mdi/js'

import { DELIMITERS, IMPORTS } from '@/constants/imports'
import { useTieStore } from '@/stores/tie'
import type { Delimiter, ImportKind, UploadProgress } from '@/typings/tie'
import { formatBytes, parseCoordinates, parseSkipLines, validateFile } from '@/validation/imports'

const props = defineProps<{ kind: ImportKind | null }>()
const emit = defineEmits<{ close: [] }>()

const tie = useTieStore()
const input = useTemplateRef<HTMLInputElement>('input')

const spec = computed(() => IMPORTS.find((item) => item.kind === props.kind))
const file = ref<File | null>(null)
const x = ref('')
const y = ref('')
const owt = ref(false)
const tvdss = ref(false)
const delimiter = ref<Delimiter>('auto')
const skipLines = ref('0')
const progress = ref<UploadProgress | null>(null)
const error = ref('')
const dragging = ref(false)

const busy = computed(() => progress.value !== null)
const needsWell = computed(() => props.kind === 'checkshot' && !tie.selection.well_id)
const processing = computed(() =>
  props.kind === 'seismic' ? 'Indexing the traces…' : 'Checking the file…',
)

watch(
  () => props.kind,
  () => {
    file.value = null
    x.value = y.value = ''
    owt.value = tvdss.value = false
    delimiter.value = 'auto'
    skipLines.value = '0'
    progress.value = null
    error.value = ''
  },
)

function choose(chosen: File | undefined) {
  dragging.value = false
  if (!chosen || !spec.value) return
  file.value = chosen
  error.value = validateFile(spec.value, chosen)
}

async function submit() {
  if (!spec.value || !props.kind) return
  if (!file.value) {
    error.value = 'Choose a file first.'
    return
  }
  const coordinates = props.kind === 'well' ? parseCoordinates(x.value, y.value) : { error: '' }
  const skipped = spec.value.delimited ? parseSkipLines(skipLines.value) : { value: 0, error: '' }
  error.value = validateFile(spec.value, file.value) || coordinates.error || skipped.error
  if (error.value) return
  progress.value = { phase: 'uploading', fraction: 0 }
  try {
    await tie.importFile(
      props.kind,
      file.value,
      {
        x: coordinates.x,
        y: coordinates.y,
        owt: owt.value,
        tvdss: tvdss.value,
        delimiter: delimiter.value,
        skipLines: skipped.value,
      },
      (update) => (progress.value = update),
    )
    emit('close')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    progress.value = null
  }
}
</script>

<template>
  <v-dialog
    :model-value="kind !== null"
    max-width="34rem"
    :persistent="busy"
    @update:model-value="emit('close')"
  >
    <v-card v-if="spec" data-testid="import-dialog" :title="spec.title">
      <v-card-text>
        <p class="hint">{{ spec.hint }}</p>

        <div
          class="drop"
          :class="{ dragging, rejected: error && file }"
          @dragover.prevent="dragging = true"
          @dragleave="dragging = false"
          @drop.prevent="choose($event.dataTransfer?.files[0])"
        >
          <v-btn
            :prepend-icon="mdiFileUploadOutline"
            :disabled="busy || needsWell"
            @click="input?.click()"
          >
            Choose file
          </v-btn>
          <span class="name">
            {{ file ? `${file.name} (${formatBytes(file.size)})` : spec.extensions.join(', ') }}
          </span>
          <input
            ref="input"
            type="file"
            :accept="spec.extensions.join(',')"
            data-testid="import-file"
            hidden
            @change="choose(($event.target as HTMLInputElement).files?.[0])"
          />
        </div>

        <template v-if="spec.delimited">
          <p class="hint">
            Layout of the columns. Skipped lines are ignored, so skip a header here too. A LAS file
            ignores both.
          </p>
          <div class="pair">
            <v-select
              v-model="delimiter"
              :items="DELIMITERS"
              label="Delimiter"
              density="compact"
              hide-details
              :disabled="busy"
              data-testid="import-delimiter"
            />
            <v-text-field
              v-model="skipLines"
              label="Lines to skip"
              type="number"
              min="0"
              step="1"
              density="compact"
              hide-details
              :disabled="busy"
              data-testid="import-skip"
            />
          </div>
        </template>

        <template v-if="kind === 'well'">
          <p class="hint">Only needed when the file has no X and Y, in metres.</p>
          <div class="pair">
            <v-text-field v-model="x" label="X" density="compact" hide-details :disabled="busy" />
            <v-text-field v-model="y" label="Y" density="compact" hide-details :disabled="busy" />
          </div>
        </template>
        <template v-if="kind === 'checkshot'">
          <p class="hint">
            {{
              needsWell ? 'Import or choose a well first.' : `For well ${tie.selection.well_id}.`
            }}
          </p>
          <v-checkbox
            v-model="owt"
            label="Time is one-way (OWT)"
            density="compact"
            hide-details
            :disabled="busy"
          />
          <v-checkbox
            v-model="tvdss"
            label="Depth is TVDSS"
            density="compact"
            hide-details
            :disabled="busy"
          />
        </template>

        <div v-if="progress" class="progress" data-testid="import-progress" aria-live="polite">
          <v-progress-linear
            :model-value="progress.fraction * 100"
            :indeterminate="progress.phase === 'processing'"
            height="6"
          />
          <span>
            {{
              progress.phase === 'processing'
                ? processing
                : `Uploading ${Math.round(progress.fraction * 100)}%`
            }}
          </span>
        </div>

        <p v-if="error" class="error" role="alert" data-testid="import-error">
          <v-icon :icon="mdiAlertCircleOutline" size="small" />
          {{ error }}
        </p>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn :disabled="busy" @click="emit('close')">Cancel</v-btn>
        <v-btn
          variant="flat"
          color="primary"
          data-testid="import-submit"
          :disabled="busy || needsWell"
          @click="submit"
        >
          Import
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.hint {
  margin: 0 0 var(--space-3);
  color: var(--color-text-muted);
}

.drop {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
  padding: var(--space-4);
  border: var(--border-width) dashed var(--color-border-control);
  border-radius: var(--radius-control);
}

.drop.dragging {
  border-style: solid;
  border-color: var(--color-action);
  background: var(--color-selected);
}

.drop.rejected {
  border-color: var(--color-danger);
}

.name {
  overflow-wrap: anywhere;
}

.pair {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-3);
}

.progress {
  display: grid;
  gap: var(--space-1);
  margin-top: var(--space-3);
}

.error {
  margin: var(--space-3) 0 0;
  color: var(--color-danger);
}
</style>

<script setup lang="ts">
import { ref } from 'vue'
import { mdiTrayArrowUp } from '@mdi/js'

import { IMPORTS } from '@/constants/imports'
import type { ImportKind } from '@/typings/tie'

defineProps<{ permanent: boolean }>()
const open = defineModel<boolean>({ default: true })
const emit = defineEmits<{ import: [kind: ImportKind] }>()

const opened = ref(['import'])

function choose(kind: ImportKind) {
  emit('import', kind)
  open.value = false
}
</script>

<template>
  <v-navigation-drawer
    v-model="open"
    :permanent="permanent"
    :temporary="!permanent"
    width="256"
    aria-label="Main menu"
  >
    <v-list v-model:opened="opened" nav density="compact">
      <v-list-group value="import">
        <template #activator="{ props }">
          <v-list-item v-bind="props" :prepend-icon="mdiTrayArrowUp" title="Import" />
        </template>
        <v-list-item
          v-for="item in IMPORTS"
          :key="item.kind"
          :prepend-icon="item.icon"
          :title="item.label"
          :data-testid="`import-${item.kind}`"
          @click="choose(item.kind)"
        />
      </v-list-group>
    </v-list>
  </v-navigation-drawer>
</template>

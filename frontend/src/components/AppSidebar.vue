<script setup lang="ts">
import { IMPORTS } from '@/constants/imports'
import type { ImportKind } from '@/typings/tie'

const props = defineProps<{ permanent: boolean }>()
const open = defineModel<boolean>({ default: true })
const emit = defineEmits<{ import: [kind: ImportKind] }>()

function choose(kind: ImportKind) {
  emit('import', kind)
  // An overlay drawer would sit behind the dialog; a permanent one stays where it is.
  if (!props.permanent) open.value = false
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
    <v-list nav density="compact">
      <v-list-item
        v-for="item in IMPORTS"
        :key="item.kind"
        :prepend-icon="item.icon"
        :title="`Import ${item.label}`"
        :data-testid="`import-${item.kind}`"
        @click="choose(item.kind)"
      />
    </v-list>
  </v-navigation-drawer>
</template>

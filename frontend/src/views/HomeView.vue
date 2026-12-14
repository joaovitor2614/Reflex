<script setup lang="ts">
import { onMounted } from 'vue'

import { useHealthStore } from '@/stores/health'

const health = useHealthStore()

onMounted(() => health.check())
</script>

<template>
  <main>
    <h1>Reflex</h1>
    <p data-testid="backend-status">Backend status: {{ health.status }}</p>
  </main>
</template>

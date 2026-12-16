import { createRouter, createWebHistory } from 'vue-router'

import TieView from '@/views/TieView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'tie',
      component: TieView,
    },
  ],
})

export default router

import 'vuetify/styles'

import { createVuetify } from 'vuetify'
import { aliases, mdi } from 'vuetify/iconsets/mdi-svg'

import css from '@/assets/styles/tokens.css?raw'
import { parseTokens, resolveToken, type Theme } from '@/utils/tokens'

/** Vuetify color name to Reflex token. */
export const THEME_TOKENS = {
  background: '--color-bg',
  surface: '--color-surface',
  'surface-variant': '--color-surface-sunken',
  'on-background': '--color-text',
  'on-surface': '--color-text',
  'on-surface-variant': '--color-text',
  primary: '--color-action',
  'on-primary': '--color-on-action',
  info: '--color-action',
  success: '--color-success',
  warning: '--color-warning',
  error: '--color-danger',
}

const tokens = parseTokens(css)

function theme(name: Theme) {
  const colors = Object.fromEntries(
    Object.entries(THEME_TOKENS).map(([key, token]) => [key, resolveToken(tokens, token, name)]),
  )
  return { dark: name === 'dark', colors }
}

export function createReflexVuetify() {
  return createVuetify({
    // `data-theme` on <html> forces a theme; otherwise it follows the OS.
    theme: {
      defaultTheme: document.documentElement.dataset.theme ?? 'system',
      themes: { light: theme('light'), dark: theme('dark') },
    },
    // Same breakpoints as DESIGN.md: 768px and 1200px.
    display: { thresholds: { xs: 0, sm: 600, md: 768, lg: 1200, xl: 1920, xxl: 2560 } },
    icons: { defaultSet: 'mdi', aliases, sets: { mdi } },
    defaults: {
      VBtn: { variant: 'outlined', elevation: 0 },
      VSelect: { variant: 'outlined', density: 'compact', hideDetails: true },
      VExpansionPanels: { elevation: 0 },
    },
  })
}

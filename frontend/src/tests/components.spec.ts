import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import AgentSteps from '@/components/AgentSteps.vue'
import MetricsBar from '@/components/MetricsBar.vue'
import { createReflexVuetify, THEME_TOKENS } from '@/plugins/vuetify'
import { metrics } from '@/tests/fixtures'

const global = { plugins: [createReflexVuetify()] }

describe('Vuetify theme', () => {
  it('takes its colors from the tokens', () => {
    const { themes } = global.plugins[0]!.theme

    expect(themes.value.light!.colors.primary).toBe('#0f6a84')
    expect(themes.value.dark!.colors.primary).toBe('#6fc3d9')
    expect(Object.keys(themes.value.light!.colors)).toEqual(
      expect.arrayContaining(Object.keys(THEME_TOKENS)),
    )
  })
})

describe('AgentSteps', () => {
  const step = {
    type: 'iteration' as const,
    number: 1,
    action: 'Time shift +12 ms',
    reason: 'The synthetic lags.',
    status: 'kept' as const,
    message: 'Correlation changed by +0.380.',
    metrics_before: metrics,
    metrics_after: { ...metrics, correlation: 0.8 },
    view: null,
  }

  it('shows only what changed and the decision until a step is opened', async () => {
    const wrapper = mount(AgentSteps, {
      props: { steps: [step], running: false, summary: '' },
      global,
    })

    expect(wrapper.text()).toContain('1. Time shift +12 ms')
    expect(wrapper.text()).toContain('Kept')
    expect(wrapper.text()).not.toContain('The synthetic lags.')

    await wrapper.get('button').trigger('click')

    for (const text of ['The synthetic lags.', '0.800', 'Lag', 'Residual phase', 'Velocity change']) {
      expect(wrapper.text()).toContain(text)
    }
  })
})

describe('MetricsBar', () => {
  it('links the four exports of a finished run', () => {
    const wrapper = mount(MetricsBar, {
      props: { metrics, initial: metrics, downloadRunId: 'run1' },
      global,
    })

    expect(wrapper.findAll('a').map((link) => link.attributes('href'))).toEqual(
      ['checkshot_tied.txt', 'logs_tied.las', 'seismic_trace.csv', 'seismic_trace.sgy'].map(
        (name) => `/api/runs/run1/exports/${name}`,
      ),
    )
  })
})

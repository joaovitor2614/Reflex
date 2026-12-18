import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { h } from 'vue'
import { VLayout } from 'vuetify/components'

import AgentStatus from '@/components/AgentStatus.vue'
import AgentSteps from '@/components/AgentSteps.vue'
import AppSidebar from '@/components/AppSidebar.vue'
import ChatPanel from '@/components/ChatPanel.vue'
import ExportDialog from '@/components/ExportDialog.vue'
import MetricsBar from '@/components/MetricsBar.vue'
import { createReflexVuetify, THEME_TOKENS } from '@/plugins/vuetify'
import { goal, metrics, view } from '@/tests/fixtures'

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
    top: null,
    stalled: 0,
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

    for (const text of [
      'The synthetic lags.',
      '0.800',
      'Lag',
      'Residual phase',
      'Velocity change',
    ]) {
      expect(wrapper.text()).toContain(text)
    }
  })
})

describe('MetricsBar', () => {
  it('offers one Export button for a finished run, and none before', () => {
    const props = { metrics, initial: metrics }
    const before = mount(MetricsBar, { props: { ...props, downloadRunId: null }, global })
    const finished = mount(MetricsBar, { props: { ...props, downloadRunId: 'run1' }, global })

    expect(before.find('[data-testid="export-open"]').exists()).toBe(false)
    expect(finished.findAll('a')).toHaveLength(0)
    expect(finished.get('[data-testid="export-open"]').text()).toBe('Export')
  })
})

describe('AppSidebar', () => {
  const choose = vi.fn<(kind: string) => void>()
  const toggle = vi.fn<(open: boolean) => void>()
  const mountSidebar = (permanent: boolean) =>
    mount(VLayout, {
      global,
      attachTo: document.body,
      slots: {
        default: () =>
          h(AppSidebar, {
            modelValue: true,
            permanent,
            onImport: choose,
            'onUpdate:modelValue': toggle,
          }),
      },
    })
  const click = (kind: string) =>
    document.querySelector<HTMLElement>(`[data-testid="import-${kind}"]`)!.click()

  beforeEach(() => {
    choose.mockClear()
    toggle.mockClear()
  })

  it('lists one import item per kind, with no dropdown', () => {
    const wrapper = mountSidebar(true)
    const items = [...document.body.querySelectorAll('[data-testid^="import-"]')]

    expect(items.map((item) => item.getAttribute('data-testid'))).toEqual([
      'import-well',
      'import-seismic',
      'import-checkshot',
      'import-wavelet',
    ])
    wrapper.unmount()
  })

  it('stays open after choosing an item when it is permanent', () => {
    const wrapper = mountSidebar(true)

    click('well')

    expect(choose).toHaveBeenCalledWith('well')
    expect(toggle).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('closes after choosing an item when it is an overlay', () => {
    const wrapper = mountSidebar(false)

    click('well')

    expect(choose).toHaveBeenCalledWith('well')
    expect(toggle).toHaveBeenCalledWith(false)
    wrapper.unmount()
  })
})

describe('ExportDialog', () => {
  it('links the four exports of a run', () => {
    const wrapper = mount(ExportDialog, {
      props: { runId: 'run1', modelValue: true },
      global,
      attachTo: document.body,
    })
    const links = [...document.body.querySelectorAll('[data-testid="export-dialog"] a')]

    expect(links.map((link) => link.getAttribute('href'))).toEqual(
      ['checkshot_tied.txt', 'logs_tied.las', 'seismic_trace.csv', 'seismic_trace.sgy'].map(
        (name) => `/api/runs/run1/exports/${name}`,
      ),
    )
    wrapper.unmount()
  })
})

describe('AgentStatus', () => {
  const props = {
    goal,
    metrics: { ...metrics, correlation: 0.84, lag_ms: 0 },
    live: null,
    running: false,
    iteration: 3,
    top: null,
    stalled: 1,
    outcome: 'target_met',
    range: null,
  }
  const mountStatus = (overrides = {}) =>
    mount(AgentStatus, { props: { ...props, ...overrides }, global })

  it('shows the choice with its reason while the agent works', () => {
    const wrapper = mountStatus({
      running: true,
      live: {
        phase: 'proposing',
        name: 'apply_bulk_shift',
        reason: 'It lags.',
        args: { shift_ms: 12 },
      },
    })

    expect(wrapper.get('[data-testid="agent-now"]').text()).toBe(
      'Chose: Time shift +12 ms. It lags.',
    )
  })

  it('marks the goals that are met, and counts iterations', () => {
    const wrapper = mountStatus()

    expect(wrapper.get('[data-testid="agent-now"]').text()).toBe('Goal met')
    expect(wrapper.get('[data-testid="meter-correlation"]').text()).toContain('0.840 of 0.8')
    expect(wrapper.find('[data-testid="meter-correlation"] .v-icon').exists()).toBe(true)
    expect(wrapper.get('[data-testid="meter-iterations"]').text()).toContain('3 of 15')
  })

  it('says when the goal was not met', () => {
    const wrapper = mountStatus({ outcome: 'max_iterations', metrics: { ...metrics, lag_ms: 12 } })

    expect(wrapper.get('[data-testid="agent-now"]').text()).toBe(
      'Goal not met: iteration limit reached',
    )
    expect(wrapper.find('[data-testid="meter-lag"] .v-icon').exists()).toBe(false)
  })
})

describe('ChatPanel', () => {
  const mountChat = (props = {}) =>
    mount(ChatPanel, { props: { messages: [], enabled: true, asking: false, ...props }, global })

  it('is locked, with the reason, until the tie has finished', () => {
    const wrapper = mountChat({ enabled: false })

    expect(wrapper.get('[data-testid="chat-locked"]').text()).toContain('opens when the tie has')
    expect(wrapper.get('[data-testid="chat-input"] input').attributes('disabled')).toBeDefined()
    expect(wrapper.get('[data-testid="chat-send"]').attributes('disabled')).toBeDefined()
  })

  it('sends the typed question and clears the field', async () => {
    const wrapper = mountChat()

    await wrapper.get('[data-testid="chat-input"] input').setValue('  Why?  ')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('ask')).toEqual([['Why?']])
    expect(
      (wrapper.get('[data-testid="chat-input"] input').element as HTMLInputElement).value,
    ).toBe('')
  })

  it('offers example questions until the conversation starts', async () => {
    const wrapper = mountChat()

    await wrapper.get('.suggestions button').trigger('click')

    expect(wrapper.emitted('ask')?.[0]).toEqual(['Why did you choose these steps?'])
    await wrapper.setProps({ messages: [{ role: 'user', content: 'Hi' }] })
    expect(wrapper.find('.suggestions').exists()).toBe(false)
  })

  it('shows the agent logo only on the agent replies', () => {
    const wrapper = mountChat({
      messages: [
        { role: 'user', content: 'Why?' },
        { role: 'assistant', content: 'Because.' },
      ],
      asking: true,
    })

    const messages = wrapper.findAll('[data-testid="chat-message"]')
    expect(messages[0]!.find('svg').exists()).toBe(false)
    expect(messages[1]!.find('svg').exists()).toBe(true)
    expect(wrapper.find('[data-testid="chat-thinking"] svg').exists()).toBe(true)
  })
})

describe('tops and range in the steps', () => {
  const topStep = {
    type: 'iteration' as const,
    number: 2,
    action: 'Top 8 → 12 ms',
    reason: 'The peak sits later on the seismic.',
    status: 'reverted' as const,
    message: 'No improvement.',
    metrics_before: metrics,
    metrics_after: metrics,
    view: null,
    top: { well_ms: 8, seismic_ms: 12, iteration: 2 },
    stalled: 1,
  }

  it('writes a top step in the color of its line, even when it was undone', () => {
    const wrapper = mount(AgentSteps, {
      props: { steps: [topStep], running: false, summary: '' },
      global,
    })

    expect(wrapper.get('.title').attributes('style')).toContain('--color-top-2')
    expect(wrapper.get('[data-testid="step-swatch"]').attributes('style')).toContain(
      '--color-top-2',
    )
  })

  it('leaves other steps in the default color', () => {
    const wrapper = mount(AgentSteps, {
      props: { steps: [{ ...topStep, top: null }], running: false, summary: '' },
      global,
    })

    expect(wrapper.find('[data-testid="step-swatch"]').exists()).toBe(false)
  })

  it('lists the chosen range with the reason', async () => {
    const range = {
      type: 'range' as const,
      top_ms: 6,
      bottom_ms: 14,
      reason: 'Clean logs and strong seismic.',
      metrics,
      view,
    }
    const wrapper = mount(AgentSteps, {
      props: { steps: [range], running: false, summary: '' },
      global,
    })

    expect(wrapper.text()).toContain('Tie range 6 to 14 ms')
    await wrapper.get('button').trigger('click')
    expect(wrapper.text()).toContain('Clean logs and strong seismic.')
  })
})

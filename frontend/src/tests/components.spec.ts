import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import AgentStatus from '@/components/AgentStatus.vue'
import AgentSteps from '@/components/AgentSteps.vue'
import ChatPanel from '@/components/ChatPanel.vue'
import MetricsBar from '@/components/MetricsBar.vue'
import { createReflexVuetify, THEME_TOKENS } from '@/plugins/vuetify'
import { goal, metrics } from '@/tests/fixtures'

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

describe('AgentStatus', () => {
  const props = {
    goal,
    metrics: { ...metrics, correlation: 0.84, lag_ms: 0 },
    live: null,
    running: false,
    iteration: 3,
    stalled: 1,
    outcome: 'target_met',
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

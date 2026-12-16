import { metrics, view } from '../../src/tests/fixtures'

const events = [
  { type: 'started', view },
  {
    type: 'iteration',
    number: 1,
    action: 'Time shift +12 ms',
    reason: 'The synthetic lags the seismic.',
    status: 'kept',
    message: 'Correlation changed by +0.380.',
    metrics_before: metrics,
    metrics_after: { ...metrics, correlation: 0.8 },
    view: { ...view, metrics: { ...metrics, correlation: 0.8 } },
  },
  {
    type: 'finished',
    status: 'target_met',
    summary: 'The tie reached the quality target.',
    metrics: { ...metrics, correlation: 0.8 },
    view: { ...view, metrics: { ...metrics, correlation: 0.8 } },
  },
]

const stream =
  events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join('') + 'event: end\ndata: {}\n\n'

describe('Tie screen', () => {
  beforeEach(() => {
    cy.intercept('GET', '/api/wells', [{ id: 'WELL-01' }])
    cy.intercept('GET', '/api/wells/WELL-01', {
      id: 'WELL-01',
      dt_curves: ['DT'],
      rhob_curves: ['RHOB'],
      checkshots: ['field'],
    }).as('well')
    cy.intercept('GET', '/api/wavelets', [{ id: 'ricker25', name: 'Ricker 25 Hz' }])
    cy.intercept('GET', '/api/llm/status', { ready: true, model: 'qwen', message: 'Model ready.' })
    cy.intercept('POST', '/api/runs', { statusCode: 201, body: { id: 'run1' } }).as('run')
    cy.intercept('GET', '/api/runs/run1/events', {
      headers: { 'content-type': 'text/event-stream' },
      body: stream,
    })
    cy.visit('/')
    cy.wait('@well')
  })

  it('runs a tie and shows the steps, tracks, metrics and downloads', () => {
    cy.contains('button', 'Run tie').click()

    cy.wait('@run').its('request.body').should('deep.include', { checkshot_id: 'field' })
    cy.get('[data-testid="summary"]').should('contain', 'quality target')
    cy.get('[data-testid="step"]').should('contain', 'Time shift +12 ms').and('contain', 'Kept')
    cy.get('[data-testid="correlation"]').should('have.text', '0.800')
    cy.get('[data-testid="track-seismic"] path.area').should('have.length', 5)
    cy.get('[data-testid="track-synthetic"] path.area').should('not.exist')
    cy.contains('a', 'Tied checkshot').should(
      'have.attr',
      'href',
      '/api/runs/run1/exports/checkshot_tied.txt',
    )
  })

  it('explains a rejected checkshot', () => {
    cy.intercept('POST', '/api/wells/WELL-01/checkshots', {
      statusCode: 422,
      body: { detail: "Line 1: expected the header 'MD_M TWT_MS'." },
    })

    cy.get('[data-testid="checkshot-file"]').selectFile({
      contents: Cypress.Buffer.from('nothing'),
      fileName: 'bad.txt',
    })

    cy.get('[role="alert"]').should('contain', 'MD_M TWT_MS')
  })
})

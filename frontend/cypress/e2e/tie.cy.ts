import { goal, metrics, view } from '../../src/tests/fixtures'

const top = { well_ms: 8, seismic_ms: 10, iteration: 2 }
const inRange = { ...view, window_ms: [9, 11] }
const withTop = { ...inRange, tops: [top], metrics: { ...metrics, correlation: 0.8 } }

const events = [
  { type: 'started', view, goal },
  {
    type: 'range',
    top_ms: 9,
    bottom_ms: 11,
    reason: 'Clean logs and strong seismic.',
    metrics,
    view: inRange,
  },
  { type: 'thinking', turn: 1 },
  { type: 'proposal', name: 'apply_bulk_shift', reason: 'It lags.', args: { shift_ms: 12 } },
  { type: 'candidate', label: 'Time shift +12 ms', view },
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
    top: null,
    stalled: 0,
  },
  { type: 'proposal', name: 'set_top', reason: 'The peak is later.', args: top },
  { type: 'candidate', label: 'Top 8 → 10 ms', view: withTop },
  {
    type: 'iteration',
    number: 2,
    action: 'Top 8 → 10 ms',
    reason: 'The peak sits later on the seismic.',
    status: 'kept',
    message: 'Correlation changed by +0.000.',
    metrics_before: { ...metrics, correlation: 0.8 },
    metrics_after: { ...metrics, correlation: 0.8 },
    view: withTop,
    top,
    stalled: 0,
  },
  {
    type: 'finished',
    status: 'target_met',
    summary: 'The tie reached the quality target.',
    metrics: { ...metrics, correlation: 0.8 },
    view: withTop,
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
    cy.intercept('GET', '/api/seismic', [{ id: 'volume' }])
    cy.intercept({ pathname: '/api/preview' }, view).as('preview')
    cy.intercept('GET', '/api/llm/status', { ready: true, model: 'qwen', message: 'Model ready.' })
    cy.intercept('POST', '/api/runs', { statusCode: 201, body: { id: 'run1' } }).as('run')
    cy.intercept('GET', '/api/runs/run1/events', {
      headers: { 'content-type': 'text/event-stream' },
      body: stream,
    })
    cy.viewport(1440, 900)
    cy.visit('/')
    cy.wait('@preview')
  })

  it('keeps the content clear of the permanent sidebar', () => {
    cy.get('[data-testid="import-well"]').should('be.visible')
    cy.get('.v-navigation-drawer').then(($drawer) => {
      const width = $drawer[0]!.getBoundingClientRect().width
      cy.get('.v-main').should(($main) => {
        assert.isAtLeast(parseFloat($main.css('padding-left')), width)
      })
    })
    cy.get('main').should('have.length', 1)
  })

  it('keeps the sidebar after an import and toggles it from the header', () => {
    cy.get('[data-testid="import-wavelet"]').click()
    cy.get('[data-testid="import-dialog"]').should('be.visible')
    cy.contains('button', 'Cancel').click()
    cy.get('.v-navigation-drawer').should('have.class', 'v-navigation-drawer--active')

    cy.get('[data-testid="menu-toggle"]').click()
    cy.get('.v-navigation-drawer').should('not.have.class', 'v-navigation-drawer--active')
    cy.get('[data-testid="menu-toggle"]').click()
    cy.get('.v-navigation-drawer').should('have.class', 'v-navigation-drawer--active')
  })

  it('shows the logs and the first synthetic before any run', () => {
    cy.get('[data-testid="track-dt"] svg.components').should('exist')
    cy.get('[data-testid="track-synthetic"] svg.components').should('exist')
    cy.get('[data-testid="correlation"]').should('have.text', '0.420')
    cy.get('[data-testid="step"]').should('not.exist')
  })

  it('runs a tie and shows the steps, tracks, metrics and downloads', () => {
    cy.contains('button', 'Run tie').click()

    cy.wait('@run').its('request.body').should('deep.include', { checkshot_id: 'field' })
    cy.get('[data-testid="summary"]').should('contain', 'quality target')
    cy.get('[data-testid="step"]').should('contain', 'Time shift +12 ms').and('contain', 'Kept')
    cy.contains('The synthetic lags the seismic.').should('not.exist')
    cy.contains('button', 'Time shift +12 ms').click()
    cy.contains('The synthetic lags the seismic.').should('be.visible')
    cy.get('[data-testid="correlation"]').should('have.text', '0.800')
    cy.get('[data-testid="agent-now"]').should('have.text', 'Goal met')
    cy.get('[data-testid="meter-iterations"]').should('contain', '2 of 15')
    cy.get('[data-testid="track-seismic"] path.area').should('have.length', 5)
    cy.get('[data-testid="track-synthetic"] path.area').should('not.exist')
    cy.get('[data-testid="export-open"]').click()
    cy.contains('a', 'Tied checkshot').should(
      'have.attr',
      'href',
      '/api/runs/run1/exports/checkshot_tied.txt',
    )
  })

  it('paints the tie range and draws each top in the color of its step', () => {
    cy.get('[data-testid="tie-range"]').should('not.exist')
    cy.contains('button', 'Run tie').click()
    cy.get('[data-testid="summary"]').should('exist')

    cy.get('[data-testid^="track-"]').then(($tracks) => {
      cy.get('[data-testid="tie-range"]').should('have.length', $tracks.length)
      cy.get('[data-testid="top-line"]').should('have.length', $tracks.length)
    })
    cy.get('[data-testid="meter-range"]').should('contain', '9 to 11 ms')
    cy.contains('button', 'Tie range 9 to 11 ms').click()
    cy.contains('Clean logs and strong seismic.').should('be.visible')

    cy.contains('.title', 'Top 8 → 10 ms').then(($title) => {
      const stepColor = getComputedStyle($title[0]!).color
      cy.get('[data-testid="top-line"]')
        .first()
        .should(($line) => {
          assert.equal(getComputedStyle($line[0]!).color, stepColor)
        })
    })
    cy.get('[data-testid="top-line"]')
      .first()
      .should(($line) => {
        assert.equal(getComputedStyle($line[0]!).borderTopStyle, 'solid')
      })
  })

  it('puts the range band and the top line on the times of the axis', () => {
    cy.contains('button', 'Run tie').click()
    cy.get('[data-testid="summary"]').should('exist')

    const tickY = (label: string) =>
      cy
        .contains('[data-testid="track-dt"] g.tick', label)
        .then(($tick) => $tick.find('line')[0]!.getBoundingClientRect().top)
    tickY('10.0').then((ten) => {
      cy.get('[data-testid="track-dt"] [data-testid="top-line"]').should(($line) => {
        // The line is 2px thick, so its middle is 1px below its top edge.
        assert.closeTo($line[0]!.getBoundingClientRect().top + 1, ten, 1.5)
      })
    })
    tickY('9.0').then((nine) => {
      cy.get('[data-testid="track-dt"] [data-testid="tie-range"]').should(($band) => {
        assert.closeTo($band[0]!.getBoundingClientRect().top, nine, 1.5)
      })
    })
  })

  it('answers questions once the tie has finished', () => {
    cy.intercept('POST', '/api/runs/run1/chat', { reply: 'The synthetic lagged by 12 ms.' }).as(
      'chat',
    )
    cy.get('[data-testid="chat-input"] input').should('be.disabled')
    cy.contains('button', 'Run tie').click()
    cy.get('[data-testid="summary"]').should('exist')

    cy.get('[data-testid="chat-input"] input').type('Why shift?{enter}')

    cy.wait('@chat')
      .its('request.body')
      .should('deep.equal', { question: 'Why shift?', history: [] })
    cy.get('[data-testid="chat-message"]').last().should('contain', 'lagged by 12 ms')
  })

  it('chooses a wavelet and fills the window with the plot', () => {
    cy.get('[data-testid="wavelet"]').click()
    cy.contains('.v-list-item', 'Ricker 25 Hz').click()
    cy.viewport(1440, 900)
    cy.contains('button', 'Run tie').click()

    cy.get('[data-testid="track-dt"] svg.components')
      .invoke('attr', 'height')
      .then((small) => {
        cy.viewport(1440, 1200)
        cy.get('[data-testid="track-dt"] svg.components').should(($svg) => {
          assert.isAbove(Number($svg.attr('height')), Number(small))
        })
      })
    cy.get('[data-testid="logplot"] > div').should(($tracks) => {
      assert.equal($tracks[0]!.scrollWidth, $tracks[0]!.clientWidth)
    })
  })

  it('sends the delimiter and the lines to skip when importing a wavelet', () => {
    cy.intercept('POST', '/api/wavelets', { statusCode: 201, body: { id: 'study' } }).as('wavelet')
    cy.intercept('GET', '/api/wavelets', []).as('wavelets')

    cy.get('[data-testid="import-wavelet"]').click()
    cy.get('[data-testid="import-delimiter"]').click()
    cy.contains('.v-list-item', 'Comma').click()
    cy.get('[data-testid="import-skip"] input').clear()
    cy.get('[data-testid="import-skip"] input').type('1')
    cy.get('[data-testid="import-file"]').selectFile(
      {
        contents: Cypress.Buffer.from('Study wavelet\ntime,amplitude\n-0.003,0.5\n0,1\n'),
        fileName: 'study.txt',
      },
      { force: true },
    )
    cy.get('[data-testid="import-submit"]').click()

    cy.wait('@wavelet')
      .its('request.body')
      .should('satisfy', (body: ArrayBuffer | string) => {
        const text = typeof body === 'string' ? body : new TextDecoder().decode(body)
        return /name="delimiter"\r\n\r\ncomma/.test(text) && /name="skip_lines"\r\n\r\n1/.test(text)
      })
  })

  it('shows no layout options for a well or a seismic volume', () => {
    cy.get('[data-testid="import-well"]').click()
    cy.get('[data-testid="import-delimiter"]').should('not.exist')
    cy.contains('button', 'Cancel').click()
    cy.get('[data-testid="import-checkshot"]').click()
    cy.get('[data-testid="import-delimiter"]').should('exist')
  })

  it('imports a seismic volume and selects it', () => {
    cy.intercept('PUT', '/api/seismic/new.sgy', { statusCode: 201, body: { id: 'new' } }).as('put')
    cy.intercept('GET', '/api/seismic', [{ id: 'volume' }, { id: 'new' }])

    cy.get('[data-testid="import-seismic"]').click()
    cy.get('[data-testid="import-file"]').selectFile(
      { contents: Cypress.Buffer.from('x'), fileName: 'new.sgy' },
      { force: true },
    )
    cy.get('[data-testid="import-submit"]').click()

    cy.wait('@put')
    cy.get('[data-testid="import-dialog"]').should('not.exist')
    cy.get('[data-testid="seismic"] input').should('have.value', 'new')
  })

  it('sends the checkshot options with the file', () => {
    cy.intercept('POST', '/api/wells/WELL-01/checkshots', {
      statusCode: 201,
      body: { id: 'tdr' },
    }).as('checkshot')

    cy.get('[data-testid="import-checkshot"]').click()
    cy.contains('label', 'Time is one-way (OWT)').click()
    cy.get('[data-testid="import-file"]').selectFile(
      { contents: Cypress.Buffer.from('x'), fileName: 'tdr.las' },
      { force: true },
    )
    cy.get('[data-testid="import-submit"]').click()

    cy.wait('@checkshot').its('request.body').should('contain', 'name="owt"')
    cy.get('[data-testid="import-dialog"]').should('not.exist')
  })

  it('refuses a file of the wrong kind without sending it', () => {
    cy.intercept('POST', '/api/wells', cy.spy().as('sent'))

    cy.get('[data-testid="import-well"]').click()
    cy.get('[data-testid="import-file"]').selectFile(
      { contents: Cypress.Buffer.from('x'), fileName: 'well.txt' },
      { force: true },
    )

    cy.get('[data-testid="import-error"]').should('contain', 'Choose a .las file.')
    cy.get('@sent').should('not.have.been.called')
  })

  it('explains a rejected checkshot', () => {
    cy.intercept('POST', '/api/wells/WELL-01/checkshots', {
      statusCode: 422,
      body: { detail: "Line 1: expected the header 'MD_M TWT_MS'." },
    })

    cy.get('[data-testid="import-checkshot"]').click()
    cy.get('[data-testid="import-file"]').selectFile(
      { contents: Cypress.Buffer.from('nothing'), fileName: 'bad.txt' },
      { force: true },
    )
    cy.get('[data-testid="import-submit"]').click()

    cy.get('[data-testid="import-error"]').should('contain', 'MD_M TWT_MS')
    cy.get('[data-testid="import-dialog"]').should('exist')
  })
})

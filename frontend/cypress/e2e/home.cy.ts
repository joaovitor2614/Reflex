describe('Home', () => {
  it('shows the backend status', () => {
    cy.intercept('GET', '/api/health', { body: { status: 'ok' } }).as('health')

    cy.visit('/')
    cy.wait('@health')

    cy.get('[data-testid="backend-status"]').should('contain', 'ok')
  })
})

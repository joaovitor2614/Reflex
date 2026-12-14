import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

const css = readFileSync(resolve(process.cwd(), 'src/assets/styles/tokens.css'), 'utf8')
const tokens = new Map(
  [...css.matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)].map((match) => [match[1]!, match[2]!.trim()]),
)

type Theme = 'light' | 'dark'

/** Follows var() and light-dark() until a hex value is reached. */
function resolveToken(name: string, theme: Theme): string {
  const value = tokens.get(name)
  if (!value) throw new Error(`Missing token ${name}`)

  const pair = value.match(/^light-dark\(var\((--[\w-]+)\), var\((--[\w-]+)\)\)$/)
  if (pair) return resolveToken(theme === 'light' ? pair[1]! : pair[2]!, theme)

  return value
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * channels[0]! + 0.7152 * channels[1]! + 0.0722 * channels[2]!
}

function contrast(a: string, b: string, theme: Theme): number {
  const [high, low] = [a, b]
    .map((name) => luminance(resolveToken(name, theme)))
    .sort((x, y) => y - x)
  return (high! + 0.05) / (low! + 0.05)
}

const surfaces = ['--color-bg', '--color-surface']

// WCAG 2.1 AA: 4.5 for text, 3 for graphics and control borders.
const textTokens = [
  '--color-text',
  '--color-text-muted',
  '--color-action',
  '--color-success',
  '--color-warning',
  '--color-danger',
]
const graphicTokens = [
  '--color-border-control',
  '--color-focus',
  '--color-seismic',
  '--color-synthetic',
  '--color-residual',
  '--color-wavelet',
  '--color-log-gamma',
  '--color-log-sonic',
  '--color-log-density',
  '--color-log-impedance',
]

describe.each(['light', 'dark'] as const)('design tokens, %s theme', (theme) => {
  it.each(textTokens)('%s is readable as text', (token) => {
    for (const surface of surfaces) {
      expect(contrast(token, surface, theme)).toBeGreaterThanOrEqual(4.5)
    }
  })

  it.each(graphicTokens)('%s is visible as a graphic', (token) => {
    for (const surface of surfaces) {
      expect(contrast(token, surface, theme)).toBeGreaterThanOrEqual(3)
    }
  })

  it('keeps button labels readable', () => {
    expect(contrast('--color-on-action', '--color-action', theme)).toBeGreaterThanOrEqual(4.5)
  })
})

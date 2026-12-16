/** Reads tokens.css, so code that needs a concrete color does not repeat it. */
export type Theme = 'light' | 'dark'

export function parseTokens(css: string): Map<string, string> {
  return new Map(
    [...css.matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)].map((match) => [match[1]!, match[2]!.trim()]),
  )
}

/** Follows var() and light-dark() until a literal value is reached. */
export function resolveToken(tokens: Map<string, string>, name: string, theme: Theme): string {
  const value = tokens.get(name)
  if (!value) throw new Error(`Missing token ${name}`)

  const pair = value.match(/^light-dark\(var\((--[\w-]+)\), var\((--[\w-]+)\)\)$/)
  if (pair) return resolveToken(tokens, theme === 'light' ? pair[1]! : pair[2]!, theme)

  return value
}

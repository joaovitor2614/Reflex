import type { ImportSpec } from '@/constants/imports'

export function formatBytes(bytes: number): string {
  if (bytes >= 1024 ** 3) return `${Number((bytes / 1024 ** 3).toFixed(1))} GB`
  if (bytes >= 1024 ** 2) return `${Number((bytes / 1024 ** 2).toFixed(1))} MB`
  return `${Math.max(Math.round(bytes / 1024), 1)} KB`
}

/** Why a file cannot be imported, or an empty string. */
export function validateFile(spec: ImportSpec, file: File): string {
  const name = file.name.toLowerCase()
  if (!spec.extensions.some((extension) => name.endsWith(extension))) {
    return `Choose a ${spec.extensions.join(' or ')} file.`
  }
  if (file.size === 0) return 'The file is empty.'
  if (file.size > spec.maxBytes) return `The file is larger than ${formatBytes(spec.maxBytes)}.`
  return ''
}

/** X and Y are optional, but only as a pair. */
export function parseCoordinates(x: string, y: string): { x?: number; y?: number; error: string } {
  if (!x.trim() && !y.trim()) return { error: '' }
  if (!x.trim() || !y.trim()) return { error: 'Enter both X and Y, or neither.' }
  const parsed = { x: Number(x.replace(',', '.')), y: Number(y.replace(',', '.')) }
  if (!Number.isFinite(parsed.x) || !Number.isFinite(parsed.y)) {
    return { error: 'X and Y must be numbers.' }
  }
  return { ...parsed, error: '' }
}

/** Lines to skip: a whole number from 0. Empty means none. */
export function parseSkipLines(text: string): { value: number; error: string } {
  if (!text.trim()) return { value: 0, error: '' }
  const value = Number(text)
  if (!Number.isInteger(value) || value < 0) {
    return { value: 0, error: 'Lines to skip must be a whole number, 0 or more.' }
  }
  return { value, error: '' }
}

import { describe, expect, it } from 'vitest'

import { IMPORTS } from '@/constants/imports'
import { formatBytes, parseCoordinates, parseSkipLines, validateFile } from '@/validation/imports'

const spec = (kind: string) => IMPORTS.find((item) => item.kind === kind)!
const file = (name: string, size = 10) => new File([new Uint8Array(size)], name)

describe('import validation', () => {
  it('accepts the extensions of each kind, in any case', () => {
    expect(validateFile(spec('seismic'), file('volume.SEGY'))).toBe('')
    expect(validateFile(spec('checkshot'), file('tdr.las'))).toBe('')
    expect(validateFile(spec('well'), file('well.txt'))).toBe('Choose a .las file.')
  })

  it('refuses empty files and files over the limit', () => {
    expect(validateFile(spec('wavelet'), file('w.txt', 0))).toBe('The file is empty.')
    const big = { name: 'v.sgy', size: 2 * 1024 ** 3 + 1 } as File
    expect(validateFile(spec('seismic'), big)).toBe('The file is larger than 2 GB.')
  })

  it('writes sizes for people', () => {
    expect([formatBytes(2048), formatBytes(5 * 1024 ** 2), formatBytes(1.5 * 1024 ** 3)]).toEqual([
      '2 KB',
      '5 MB',
      '1.5 GB',
    ])
  })

  it('takes X and Y as a pair, with a decimal comma if needed', () => {
    expect(parseCoordinates('', '')).toEqual({ error: '' })
    expect(parseCoordinates('1', '').error).toBe('Enter both X and Y, or neither.')
    expect(parseCoordinates('a', '2').error).toBe('X and Y must be numbers.')
    expect(parseCoordinates('500000,5', '7000000')).toEqual({ x: 500000.5, y: 7000000, error: '' })
  })

  it('offers delimiter and lines to skip for the text files only', () => {
    expect(IMPORTS.filter((item) => item.delimited).map((item) => item.kind)).toEqual([
      'checkshot',
      'wavelet',
    ])
  })

  it('takes lines to skip as a whole number from zero', () => {
    expect(parseSkipLines('')).toEqual({ value: 0, error: '' })
    expect(parseSkipLines('3')).toEqual({ value: 3, error: '' })
    for (const bad of ['-1', '1.5', 'x'])
      expect(parseSkipLines(bad).error).toContain('whole number')
  })
})

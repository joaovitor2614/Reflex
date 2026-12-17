import { mdiChartTimelineVariant, mdiCubeOutline, mdiFileChartOutline, mdiSineWave } from '@mdi/js'

import type { ImportKind } from '@/typings/tie'

export interface ImportSpec {
  kind: ImportKind
  label: string
  title: string
  hint: string
  extensions: string[]
  maxBytes: number
  icon: string
}

/** The sizes match the backend limits. */
export const IMPORTS: ImportSpec[] = [
  {
    kind: 'well',
    label: 'Well (LAS 2.0)',
    title: 'Import a well',
    hint: 'A vertical well in a LAS 2.0 file, with depth in metres, a sonic curve and a density curve.',
    extensions: ['.las'],
    maxBytes: 100 * 1024 ** 2,
    icon: mdiFileChartOutline,
  },
  {
    kind: 'seismic',
    label: 'Seismic (SEG-Y)',
    title: 'Import a seismic volume',
    hint: 'A 3D post-stack SEG-Y in time. The well is linked to it by X and Y, so both must use the same coordinate system.',
    extensions: ['.sgy', '.segy'],
    maxBytes: 2 * 1024 ** 3,
    icon: mdiCubeOutline,
  },
  {
    kind: 'checkshot',
    label: 'Checkshot',
    title: 'Import a checkshot',
    hint: 'A .txt with MD_M and TWT_MS columns, or a LAS with a depth and a time curve. Points outside the logs are ignored.',
    extensions: ['.txt', '.las'],
    maxBytes: 5_000_000,
    icon: mdiChartTimelineVariant,
  },
  {
    kind: 'wavelet',
    label: 'Wavelet',
    title: 'Import a wavelet',
    hint: 'A .txt with two columns, time and amplitude. Without negative times, the middle sample is time zero.',
    extensions: ['.txt'],
    maxBytes: 1_000_000,
    icon: mdiSineWave,
  },
]

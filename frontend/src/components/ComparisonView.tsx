import { Link } from 'react-router-dom'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import type { Comparison, DifferenceKey } from '../types/api'
import { formatDelta, formatNumber } from '../utils/format'
import { CoverArt, MiniWaveform } from './art'
import {
  A_COLOR,
  B_COLOR,
  BandsComparison,
  LevelDifferences,
  PairChart,
  SpectrumOverlay,
} from './charts'
import { ErrorNote, Loading } from './ui'

interface Row {
  key: DifferenceKey
  label: string
  digits: number
  /** Multiplier for display, e.g. ratios shown as percentages. */
  scale?: number
}

const ROWS: Row[] = [
  { key: 'bpm', label: 'Tempo, BPM (estimate)', digits: 1 },
  { key: 'duration_seconds', label: 'Duration, seconds', digits: 1 },
  { key: 'integrated_lufs', label: 'Integrated loudness, LUFS', digits: 1 },
  { key: 'rms_dbfs', label: 'RMS level, dBFS', digits: 1 },
  { key: 'sample_peak_dbfs', label: 'Sample peak, dBFS', digits: 1 },
  { key: 'true_peak_dbtp', label: 'True peak, dBTP', digits: 1 },
  { key: 'spectral_centroid_hz', label: 'Spectral centroid, Hz', digits: 0 },
  { key: 'spectral_bandwidth_hz', label: 'Spectral bandwidth, Hz', digits: 0 },
  { key: 'zero_crossing_rate', label: 'Zero-crossing rate', digits: 3 },
  { key: 'bass_ratio', label: 'Bass share, %', digits: 1, scale: 100 },
  { key: 'mid_ratio', label: 'Mid share, %', digits: 1, scale: 100 },
  { key: 'treble_ratio', label: 'Treble share, %', digits: 1, scale: 100 },
]

const PAIRS: DifferenceKey[] = [
  'bpm',
  'duration_seconds',
  'spectral_centroid_hz',
  'spectral_bandwidth_hz',
  'zero_crossing_rate',
]
const LEVELS: [DifferenceKey, string][] = [
  ['integrated_lufs', 'Loudness (LU)'],
  ['rms_dbfs', 'RMS (dB)'],
  ['sample_peak_dbfs', 'Sample peak (dB)'],
  ['true_peak_dbtp', 'True peak (dB)'],
]

export function ComparisonView({ comparison }: { comparison: Comparison }) {
  const { a, b, differences } = comparison
  const spectra = useAsync(`spectra:${a.job_id}:${b.job_id}`, () =>
    Promise.all([api.visualization(a.job_id), api.visualization(b.job_id)]),
  )
  const scaled = (value: number | null, row: Row) =>
    value === null ? null : value * (row.scale ?? 1)
  const levels = LEVELS.flatMap(([key, name]) => {
    const value = differences[key]
    return value === null ? [] : [{ name, value }]
  })
  const bands = (['bass', 'mid', 'treble'] as const).flatMap((band) => {
    const left = a[`${band}_ratio`]
    const right = b[`${band}_ratio`]
    return left === null || right === null
      ? []
      : [{ name: band[0].toUpperCase() + band.slice(1), a: left * 100, b: right * 100 }]
  })

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2">
        {[a, b].map((side, i) => (
          <div key={side.job_id} className={`card ${i ? '!border-cyan' : '!border-violet'}`}>
            <div className="flex items-center gap-4">
              <CoverArt id={side.track_id} className="size-16" />
              <div className="min-w-0">
                <div className={`font-semibold ${i ? 'text-cyan' : 'text-lilac'}`}>
                  Track {i ? 'B' : 'A'}
                </div>
                <Link
                  to={`/tracks/${side.track_id}?job=${side.job_id}`}
                  className="link font-display text-xl break-words"
                >
                  {side.track_title}
                </Link>
                <p className="text-muted">
                  {side.key ? `${side.key} (estimate)` : 'No reliable key'}
                </p>
              </div>
            </div>
            {spectra.data && (
              <div className="mt-4">
                <MiniWaveform
                  peaks={spectra.data[i].waveform_peaks}
                  color={i ? B_COLOR : A_COLOR}
                />
              </div>
            )}
          </div>
        ))}
      </div>
      {comparison.warnings.length > 0 && (
        <ul className="rounded-2xl border border-orange/50 bg-orange/10 p-4 text-orange">
          {comparison.warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      )}
      <section className="card overflow-x-auto">
        <table className="w-full min-w-[480px] text-left">
          <thead className="text-xs text-muted">
            <tr>
              <th className="p-2 font-medium">Measurement</th>
              <th className="p-2 font-medium text-lilac">A</th>
              <th className="p-2 font-medium text-cyan">B</th>
              <th className="p-2 font-medium">B − A</th>
            </tr>
          </thead>
          <tbody>
            {ROWS.map((row) => (
              <tr key={row.key} className="border-t border-line">
                <th scope="row" className="p-2 py-3 font-normal">
                  {row.label}
                </th>
                <td className="p-2">{formatNumber(scaled(a[row.key], row), row.digits)}</td>
                <td className="p-2">{formatNumber(scaled(b[row.key], row), row.digits)}</td>
                <td className="p-2">
                  <span className="rounded-full bg-[#252858] px-3 py-1 font-semibold">
                    {formatDelta(scaled(differences[row.key], row), row.digits)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {levels.length > 0 && (
        <section className="card min-w-0">
          <h2 className="text-lg font-semibold">Level differences (B − A)</h2>
          <p className="mb-3 text-sm text-muted">To the right means B is higher.</p>
          <LevelDifferences rows={levels} />
        </section>
      )}
      <section className="card">
        <h2 className="mb-3 text-lg font-semibold">Side by side</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
          {ROWS.filter((row) => PAIRS.includes(row.key)).map((row) => {
            const left = a[row.key]
            const right = b[row.key]
            return left === null || right === null ? null : (
              <PairChart key={row.key} title={row.label} a={left} b={right} digits={row.digits} />
            )
          })}
        </div>
      </section>
      <div className="grid gap-4 lg:grid-cols-2">
        {bands.length > 0 && (
          <section className="card min-w-0">
            <h2 className="mb-3 text-lg font-semibold">Band distribution</h2>
            <BandsComparison rows={bands} />
          </section>
        )}
        <section className="card min-w-0">
          <h2 className="mb-3 text-lg font-semibold">Average spectrum (dB)</h2>
          {spectra.loading && <Loading />}
          {spectra.error && <ErrorNote message={spectra.error} retry={spectra.reload} />}
          {spectra.data && <SpectrumOverlay a={spectra.data[0]} b={spectra.data[1]} />}
        </section>
      </div>
    </>
  )
}

import type { Result, Visualization } from '../types/api'
import { formatNumber, MISSING, withUnit } from '../utils/format'
import { SpectrumChart } from './charts'
import { Spectrogram } from './Spectrogram'
import { StatCard } from './ui'

function Bands({ result }: { result: Result }) {
  const bands: [string, number | null, string][] = [
    ['Bass, 20–250 Hz', result.bass_ratio, 'from-[#6d4df2] to-lilac'],
    ['Mid, 250 Hz–4 kHz', result.mid_ratio, 'from-[#1d7fc4] to-cyan'],
    ['Treble, 4–20 kHz', result.treble_ratio, 'from-[#c0408c] to-pink'],
  ]
  return (
    <div className="flex flex-col gap-5">
      {bands.map(([label, ratio, color]) => (
        <div key={label}>
          <div className="mb-2 flex justify-between">
            <span>{label}</span>
            <span className="font-semibold">
              {ratio === null ? MISSING : `${formatNumber(ratio * 100)}%`}
            </span>
          </div>
          <div className="h-3 rounded-full bg-[#23264a]">
            <div
              className={`h-3 rounded-full bg-linear-to-r ${color}`}
              style={{ width: `${(ratio ?? 0) * 100}%` }}
            />
          </div>
        </div>
      ))}
      <p className="text-xs text-muted">
        Relative share of spectral power. It does not rate mix quality.
      </p>
    </div>
  )
}

export function ResultView({ result, chart }: { result: Result; chart: Visualization | null }) {
  const others = result.bpm_candidates.slice(1).map((c) => `${formatNumber(c.bpm)} BPM`)
  const keys = result.key_candidates.slice(1).map((c) => c.name)
  return (
    <>
      {result.warnings.length > 0 && (
        <section
          aria-label="Notes"
          className="rounded-2xl border border-orange/50 bg-orange/10 p-4"
        >
          <ul className="list-inside list-disc text-orange">
            {result.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </section>
      )}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon="logo"
          tone="lilac"
          label="Tempo (estimate)"
          value={withUnit(result.bpm, 'BPM')}
          note={
            others.length
              ? `Also possible: ${others.join(', ')}. Half or double time errors are common.`
              : 'Needs a clear, steady beat.'
          }
        />
        <StatCard
          icon="note"
          tone="cyan"
          label="Key (estimate)"
          value={result.key ?? MISSING}
          note={
            result.key_confidence === null
              ? 'Needs clear tonal content.'
              : `Heuristic confidence ${formatNumber(result.key_confidence, 2)}, not a probability. Next: ${keys.join(', ')}.`
          }
        />
        <StatCard
          icon="volume"
          tone="pink"
          label="Integrated loudness"
          value={withUnit(result.integrated_lufs, 'LUFS')}
          note="Gated and frequency weighted (ITU-R BS.1770)."
        />
        <StatCard
          icon="pulse"
          tone="orange"
          label="RMS level"
          value={withUnit(result.rms_dbfs, 'dBFS')}
          note="Unweighted average level. Not the same as LUFS."
        />
        <StatCard
          icon="peak"
          tone="orange"
          label="Sample peak"
          value={withUnit(result.sample_peak_dbfs, 'dBFS')}
          note={`True peak: ${withUnit(result.true_peak_dbtp, 'dBTP')} (approximation).`}
        />
        <StatCard
          icon="target"
          tone="lilac"
          label="Spectral centroid"
          value={withUnit(result.spectral_centroid_hz, 'Hz', 0)}
          note="Loosely tracks brightness."
        />
        <StatCard
          icon="width"
          tone="cyan"
          label="Spectral bandwidth"
          value={withUnit(result.spectral_bandwidth_hz, 'Hz', 0)}
          note="Spread around the centroid. Not stereo width."
        />
        <StatCard
          icon="wave"
          tone="pink"
          label="Zero-crossing rate"
          value={formatNumber(result.zero_crossing_rate, 3)}
          note="Mostly reflects noise and high-frequency content."
        />
      </div>
      {chart && (
        <section className="card">
          <h2 className="mb-4 text-lg font-semibold">Spectrogram</h2>
          <Spectrogram data={chart} />
        </section>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        {chart && (
          <section className="card min-w-0">
            <h2 className="mb-4 text-lg font-semibold">Frequency spectrum (average, dB)</h2>
            <SpectrumChart data={chart} />
          </section>
        )}
        <section className="card">
          <h2 className="mb-4 text-lg font-semibold">Band distribution</h2>
          <Bands result={result} />
        </section>
      </div>
      <p className="text-xs text-muted">
        Analyzer version {result.analyzer_version}. A dash means the value could not be measured.
      </p>
    </>
  )
}

import { Link } from 'react-router-dom'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import type { TrackWithAnalysis } from '../types/api'
import { formatDuration, formatNumber } from '../utils/format'
import { CoverArt, MiniWaveform } from './art'

export function LatestAnalysis({ track }: { track: TrackWithAnalysis }) {
  const summary = track.latest_result!
  const chart = useAsync(`peaks:${summary.job_id}`, () => api.visualization(summary.job_id))
  const facts = [
    summary.bpm === null ? null : `${formatNumber(summary.bpm, 0)} BPM (est.)`,
    summary.key === null ? null : `${summary.key} (est.)`,
    formatDuration(track.duration_seconds),
  ].filter(Boolean)
  return (
    <section
      className="card shadow-[0_20px_60px_rgba(40,24,120,0.35)]"
      aria-label="Latest analyzed track"
    >
      <div className="mb-5 flex flex-wrap items-center gap-4">
        <CoverArt id={track.id} className="size-19 !rounded-2xl" />
        <div className="min-w-0 flex-1 basis-56">
          <div className="text-xs text-muted">Latest analyzed track on this page</div>
          <h2 className="text-xl font-semibold break-words">{track.title}</h2>
          <p className="text-muted">{facts.join(' · ')}</p>
        </div>
        <Link to={`/tracks/${track.id}?job=${summary.job_id}`} className="btn btn-ghost">
          Open full analysis
        </Link>
      </div>
      {chart.data ? <MiniWaveform peaks={chart.data.waveform_peaks} /> : <div className="h-24" />}
    </section>
  )
}

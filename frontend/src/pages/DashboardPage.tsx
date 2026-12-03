import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CoverArt } from '../components/art'
import { LatestAnalysis } from '../components/LatestAnalysis'
import { ErrorNote, Loading, PageHeader, Pager, StatCard, StatusBadge } from '../components/ui'
import { useAsync, useInterval } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatBytes, formatDuration, formatNumber, MISSING } from '../utils/format'

const LIMIT = 10

export function DashboardPage() {
  const [offset, setOffset] = useState(0)
  const stats = useAsync('stats', api.stats)
  const tracks = useAsync(`tracks:${offset}`, () => api.tracks(LIMIT, offset))
  const busy =
    (stats.data?.active_job_count ?? 0) > 0 ||
    !!tracks.data?.items.some((t) => ['queued', 'running'].includes(t.latest_job?.status ?? ''))
  const latest = tracks.data?.items.find((track) => track.latest_result)
  const { reload: reloadStats } = stats
  const { reload: reloadTracks } = tracks
  useInterval(reloadStats, 3000, busy)
  useInterval(reloadTracks, 3000, busy)

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle="Your tracks and their latest measurements."
        actions={
          <Link to="/analyze" className="btn btn-primary">
            Upload track
          </Link>
        }
      />
      {stats.error && <ErrorNote message={stats.error} retry={stats.reload} />}
      {stats.data && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            icon="note"
            tone="lilac"
            label="Tracks"
            value={String(stats.data.track_count)}
          />
          <StatCard
            icon="pulse"
            tone="cyan"
            label="Analyzed"
            value={String(stats.data.analyzed_track_count)}
            note={
              stats.data.active_job_count ? `${stats.data.active_job_count} in progress` : undefined
            }
          />
          <StatCard
            icon="compare"
            tone="pink"
            label="Comparisons"
            value={String(stats.data.comparison_count)}
          />
          <StatCard
            icon="disk"
            tone="orange"
            label="Storage"
            value={formatBytes(stats.data.storage_bytes)}
            note={`of ${formatBytes(stats.data.limits.quota_bytes)}`}
          />
        </div>
      )}
      {latest && <LatestAnalysis track={latest} />}
      <section className="card" aria-labelledby="tracks-title">
        <h2 id="tracks-title" className="mb-3 text-lg font-semibold">
          Tracks
        </h2>
        {tracks.loading && <Loading />}
        {tracks.error && <ErrorNote message={tracks.error} retry={tracks.reload} />}
        {tracks.data?.total === 0 && (
          <p className="text-muted">
            No tracks yet.{' '}
            <Link to="/analyze" className="link">
              Upload your first one.
            </Link>
          </p>
        )}
        {!!tracks.data?.total && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left">
              <thead className="text-xs text-muted">
                <tr>
                  {['Title', 'Format', 'Length', 'BPM (est.)', 'Key (est.)', 'LUFS', 'Status'].map(
                    (heading) => (
                      <th key={heading} className="p-2 font-medium">
                        {heading}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {tracks.data.items.map((track) => (
                  <tr key={track.id} className="border-t border-line">
                    <td className="max-w-64 truncate p-2 py-3">
                      <Link
                        to={`/tracks/${track.id}`}
                        className="link flex items-center gap-3 font-medium"
                      >
                        <CoverArt id={track.id} />
                        <span className="truncate">{track.title}</span>
                      </Link>
                    </td>
                    <td className="p-2 text-muted">{track.file_format.toUpperCase()}</td>
                    <td className="p-2">{formatDuration(track.duration_seconds)}</td>
                    <td className="p-2">{formatNumber(track.latest_result?.bpm, 0)}</td>
                    <td className="p-2">{track.latest_result?.key ?? MISSING}</td>
                    <td className="p-2">{formatNumber(track.latest_result?.integrated_lufs)}</td>
                    <td className="p-2">
                      <StatusBadge status={track.latest_job?.status ?? null} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {tracks.data && <Pager {...tracks.data} onChange={setOffset} />}
      </section>
    </>
  )
}

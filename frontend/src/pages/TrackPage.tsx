import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { LyricsPanel } from '../components/LyricsPanel'
import { Player } from '../components/Player'
import { ResultView } from '../components/ResultView'
import { ConfirmButton, ErrorNote, Loading, PageHeader, StatusBadge } from '../components/ui'
import { useAsync, useInterval } from '../hooks/useAsync'
import { api } from '../services/api'
import { STATUS } from '../utils/status'
import { formatBytes, formatDate, formatDuration, formatNumber } from '../utils/format'

export function TrackPage() {
  const { trackId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const track = useAsync(`track:${trackId}`, () => api.track(trackId))
  const jobs = useAsync(`jobs:${trackId}`, () => api.history({ trackId, limit: 50 }))
  const [actionError, setActionError] = useState<string | null>(null)
  const [starting, setStarting] = useState(false)

  const requested = params.get('job')
  const job = jobs.data?.items.find((item) => item.id === requested) ?? jobs.data?.items[0]
  const active =
    jobs.data?.items.some((item) => ['queued', 'running'].includes(item.status)) ?? false
  const succeeded = job?.status === 'succeeded' ? job.id : null

  const { reload: reloadJobs } = jobs
  const refresh = useCallback(() => reloadJobs(), [reloadJobs])
  useInterval(refresh, 1500, active)

  const result = useAsync(`result:${succeeded}`, () =>
    succeeded ? api.result(succeeded) : Promise.resolve(null),
  )
  const chart = useAsync(`chart:${succeeded}`, () =>
    succeeded ? api.visualization(succeeded) : Promise.resolve(null),
  )

  if (track.error) return <ErrorNote message={track.error} retry={track.reload} />
  if (!track.data) return <Loading />
  const info = track.data

  const analyze = async () => {
    setStarting(true)
    setActionError(null)
    try {
      const created = await api.analyze(trackId)
      setParams({ job: created.id })
      jobs.reload()
    } catch (failure) {
      setActionError((failure as Error).message)
    } finally {
      setStarting(false)
    }
  }

  return (
    <>
      <PageHeader
        title={info.title}
        subtitle={`${info.file_format.toUpperCase()} · ${formatDuration(info.duration_seconds)} · ${formatNumber(info.sample_rate_hz / 1000)} kHz · ${info.channel_count === 1 ? 'Mono' : 'Stereo'} · ${formatBytes(info.size_bytes)}`}
        actions={
          <>
            <button
              type="button"
              className="btn btn-primary"
              onClick={analyze}
              disabled={active || starting || !jobs.data}
            >
              {jobs.data?.total ? 'Analyze again' : 'Analyze'}
            </button>
            {succeeded && (
              <Link to={`/compare?a=${succeeded}`} className="btn btn-ghost">
                Compare
              </Link>
            )}
            <ConfirmButton
              label="Delete"
              warning="Deletes the file, its analyses and any comparisons using it."
              onConfirm={async () => {
                await api.deleteTrack(trackId)
                navigate('/')
              }}
            />
          </>
        }
      />
      {actionError && <ErrorNote message={actionError} />}
      {/* Wait for the peaks so the player is not built twice. */}
      {!jobs.loading && !(succeeded && chart.loading) && (
        <Player
          trackId={trackId}
          peaks={chart.data?.waveform_peaks ?? null}
          duration={info.duration_seconds}
        />
      )}

      {jobs.error && <ErrorNote message={jobs.error} retry={jobs.reload} />}
      {!!jobs.data?.items.length && job && (
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex flex-wrap items-center gap-2">
            Analysis
            <select
              className="field !w-auto"
              value={job.id}
              onChange={(event) => setParams({ job: event.target.value })}
            >
              {jobs.data.items.map((item) => (
                <option key={item.id} value={item.id}>
                  {formatDate(item.created_at)} ({STATUS[item.status][0]})
                </option>
              ))}
            </select>
          </label>
          <StatusBadge status={job.status} />
        </div>
      )}
      {jobs.data?.total === 0 && (
        <p className="card text-muted">This track has not been analyzed yet.</p>
      )}
      {job && (job.status === 'queued' || job.status === 'running') && (
        <div className="card">
          <Loading
            label={job.status === 'queued' ? 'Waiting for the worker…' : 'Analyzing the audio…'}
          />
        </div>
      )}
      {job?.status === 'failed' && (
        <ErrorNote message={job.error_message ?? 'The analysis failed.'} />
      )}
      {succeeded && (
        <>
          {result.error && <ErrorNote message={result.error} retry={result.reload} />}
          {chart.error && <ErrorNote message={chart.error} retry={chart.reload} />}
          {result.loading && <Loading />}
          {result.data && <ResultView result={result.data} chart={chart.data} />}
        </>
      )}
      <LyricsPanel trackId={trackId} />
    </>
  )
}

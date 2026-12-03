import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorNote, Loading, PageHeader, Pager, StatusBadge } from '../components/ui'
import { useAsync, useInterval } from '../hooks/useAsync'
import { api } from '../services/api'
import type { JobStatus } from '../types/api'
import { formatDate, formatNumber, MISSING } from '../utils/format'

const LIMIT = 15

export function HistoryPage() {
  const [offset, setOffset] = useState(0)
  const [status, setStatus] = useState<JobStatus | ''>('')
  const history = useAsync(`history:${offset}:${status}`, () =>
    api.history({ limit: LIMIT, offset, status: status || undefined }),
  )
  const active = history.data?.items.some((item) => ['queued', 'running'].includes(item.status))
  const { reload } = history
  useInterval(reload, 3000, !!active)

  return (
    <>
      <PageHeader
        title="Analysis history"
        subtitle="Every analysis is kept until its track is deleted."
      />
      <section className="card">
        <label className="mb-4 flex flex-wrap items-center gap-2">
          Status
          <select
            className="field !w-auto"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as JobStatus | '')
              setOffset(0)
            }}
          >
            <option value="">All</option>
            <option value="queued">Queued</option>
            <option value="running">Analyzing</option>
            <option value="succeeded">Complete</option>
            <option value="failed">Failed</option>
          </select>
        </label>
        {history.loading && <Loading />}
        {history.error && <ErrorNote message={history.error} retry={history.reload} />}
        {history.data?.total === 0 && <p className="text-muted">No analyses to show.</p>}
        {!!history.data?.items.length && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left">
              <thead className="text-xs text-muted">
                <tr>
                  {['Track', 'Requested', 'BPM (est.)', 'Key (est.)', 'LUFS', 'Status'].map(
                    (heading) => (
                      <th key={heading} className="p-2 font-medium">
                        {heading}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {history.data.items.map((item) => (
                  <tr key={item.id} className="border-t border-line">
                    <td className="max-w-64 truncate p-2 py-3">
                      <Link
                        className="link font-medium"
                        to={`/tracks/${item.track_id}?job=${item.id}`}
                      >
                        {item.track_title}
                      </Link>
                    </td>
                    <td className="p-2 text-muted">{formatDate(item.created_at)}</td>
                    <td className="p-2">{formatNumber(item.summary?.bpm, 0)}</td>
                    <td className="p-2">{item.summary?.key ?? MISSING}</td>
                    <td className="p-2">{formatNumber(item.summary?.integrated_lufs)}</td>
                    <td className="p-2">
                      <StatusBadge status={item.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {history.data && <Pager {...history.data} onChange={setOffset} />}
      </section>
    </>
  )
}

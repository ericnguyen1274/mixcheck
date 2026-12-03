import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ComparisonView } from '../components/ComparisonView'
import { ConfirmButton, ErrorNote, Loading, PageHeader } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import type { HistoryItem } from '../types/api'
import { formatDate } from '../utils/format'

function Picker(props: {
  label: string
  value: string
  items: HistoryItem[]
  onChange: (value: string) => void
}) {
  return (
    <label className="min-w-0 flex-1 basis-64">
      {props.label}
      <select
        required
        className="field mt-1"
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
      >
        <option value="">Choose an analysis</option>
        {props.items.map((item) => (
          <option key={item.id} value={item.id}>
            {item.track_title} · {formatDate(item.created_at)}
          </option>
        ))}
      </select>
    </label>
  )
}

export function ComparePage() {
  const [params, setParams] = useSearchParams()
  const selectedId = params.get('id')
  const analyses = useAsync('succeeded', () => api.history({ status: 'succeeded', limit: 100 }))
  const saved = useAsync('comparisons', api.comparisons)
  const comparison = useAsync(`comparison:${selectedId}`, () =>
    selectedId ? api.comparison(selectedId) : Promise.resolve(null),
  )
  const [a, setA] = useState(params.get('a') ?? '')
  const [b, setB] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const items = analyses.data?.items ?? []
  const trackOf = (id: string) => items.find((item) => item.id === id)?.track_id
  const sameTrack = !!a && !!b && trackOf(a) === trackOf(b)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const created = await api.compare(a, b)
      setParams({ id: created.id })
      saved.reload()
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader
        title="Track comparison"
        subtitle="Differences are B minus A. These numbers do not judge mix quality."
      />
      <form onSubmit={submit} className="card flex flex-wrap items-end gap-4">
        <Picker label="Track A" value={a} items={items} onChange={setA} />
        <Picker label="Track B" value={b} items={items} onChange={setB} />
        <button type="submit" className="btn btn-primary" disabled={busy || !a || !b || sameTrack}>
          Compare
        </button>
        {sameTrack && <p className="w-full text-orange">Choose two different tracks.</p>}
        {analyses.data && new Set(items.map((item) => item.track_id)).size < 2 && (
          <p className="w-full text-muted">Analyze at least two tracks to compare them.</p>
        )}
      </form>
      {error && <ErrorNote message={error} />}
      {analyses.error && <ErrorNote message={analyses.error} retry={analyses.reload} />}
      {selectedId && comparison.loading && <Loading />}
      {selectedId && comparison.error && <ErrorNote message={comparison.error} />}
      {comparison.data && <ComparisonView comparison={comparison.data} />}
      <section className="card">
        <h2 className="mb-3 text-lg font-semibold">Saved comparisons</h2>
        {saved.loading && <Loading />}
        {saved.error && <ErrorNote message={saved.error} retry={saved.reload} />}
        {saved.data?.total === 0 && <p className="text-muted">None yet.</p>}
        <ul className="flex flex-col divide-y divide-line">
          {saved.data?.items.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <button
                type="button"
                className="link min-w-0 cursor-pointer text-left break-words"
                onClick={() => setParams({ id: item.id })}
              >
                A: {item.track_a_title} / B: {item.track_b_title}
              </button>
              <ConfirmButton
                label="Delete"
                warning="Delete this comparison?"
                onConfirm={async () => {
                  await api.deleteComparison(item.id)
                  if (item.id === selectedId) setParams({})
                  saved.reload()
                }}
              />
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}

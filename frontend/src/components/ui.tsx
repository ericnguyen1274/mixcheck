import { useState, type ReactNode } from 'react'
import type { JobStatus } from '../types/api'
import { STATUS } from '../utils/status'
import { Icon, type IconName } from './Icon'

export function PageHeader(props: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl font-bold break-words sm:text-3xl">{props.title}</h1>
        {props.subtitle && <p className="mt-1 text-muted">{props.subtitle}</p>}
      </div>
      {props.actions && <div className="flex flex-wrap gap-3">{props.actions}</div>}
    </header>
  )
}

const TONES = {
  lilac: 'bg-[#28205e] text-lilac',
  cyan: 'bg-[#103a52] text-cyan',
  pink: 'bg-[#4a1c46] text-pink',
  orange: 'bg-[#47291f] text-orange',
}

export function StatCard(props: {
  icon: IconName
  tone: keyof typeof TONES
  label: string
  value: string
  note?: ReactNode
}) {
  return (
    <div className="card !p-5">
      <div className="flex items-center gap-4">
        <span
          className={`flex size-13 shrink-0 items-center justify-center rounded-full ${TONES[props.tone]}`}
        >
          <Icon name={props.icon} />
        </span>
        <div className="min-w-0">
          <div className="text-muted">{props.label}</div>
          <div className="font-display text-xl font-semibold break-words">{props.value}</div>
        </div>
      </div>
      {props.note && <p className="mt-3 text-xs leading-relaxed text-muted">{props.note}</p>}
    </div>
  )
}

export function StatusBadge({ status }: { status: JobStatus | null }) {
  const [label, style] = status ? STATUS[status] : ['Not analyzed', 'border-line text-muted']
  return (
    <span
      className={`inline-block rounded-full border px-3 py-1 text-xs whitespace-nowrap ${style}`}
    >
      {label}
    </span>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-6 text-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-violet border-t-transparent" />
      {label}
    </div>
  )
}

export function ErrorNote({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-2xl border border-bad/50 bg-bad/10 p-4 text-bad"
    >
      <span>{message}</span>
      {retry && (
        <button type="button" className="btn btn-danger" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  )
}

export function Pager(props: {
  total: number
  limit: number
  offset: number
  onChange: (offset: number) => void
}) {
  if (props.total <= props.limit && props.offset === 0) return null
  const last = Math.min(props.total, props.offset + props.limit)
  return (
    <nav aria-label="Pagination" className="mt-4 flex flex-wrap items-center justify-end gap-3">
      <span className="text-muted">
        {Math.min(props.offset + 1, last)}–{last} of {props.total}
      </span>
      <button
        type="button"
        className="btn btn-ghost"
        disabled={props.offset === 0}
        onClick={() => props.onChange(Math.max(0, props.offset - props.limit))}
      >
        Previous
      </button>
      <button
        type="button"
        className="btn btn-ghost"
        disabled={last >= props.total}
        onClick={() => props.onChange(props.offset + props.limit)}
      >
        Next
      </button>
    </nav>
  )
}

/** A delete button that asks for confirmation in place. */
export function ConfirmButton(props: {
  label: string
  warning: string
  onConfirm: () => Promise<void>
}) {
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (!asking) {
    return (
      <button type="button" className="btn btn-danger" onClick={() => setAsking(true)}>
        {props.label}
      </button>
    )
  }
  const confirm = async () => {
    setBusy(true)
    setError(null)
    try {
      await props.onConfirm()
      setAsking(false)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div role="group" aria-label="Confirm deletion" className="flex flex-wrap items-center gap-2">
      <span className="text-sm text-bad">{error ?? props.warning}</span>
      <button type="button" className="btn btn-danger" disabled={busy} onClick={confirm}>
        Yes, delete
      </button>
      <button
        type="button"
        className="btn btn-ghost"
        disabled={busy}
        onClick={() => setAsking(false)}
      >
        Cancel
      </button>
    </div>
  )
}

export const MISSING = '—'

export function formatDuration(seconds: number): string {
  const total = Math.round(seconds)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

export function formatBytes(bytes: number): string {
  if (bytes >= 1024 ** 3) return `${+(bytes / 1024 ** 3).toFixed(1)} GB`
  if (bytes >= 1024 ** 2) return `${+(bytes / 1024 ** 2).toFixed(1)} MB`
  return `${Math.ceil(bytes / 1024)} KB`
}

/** null means the value could not be measured, which is not the same as zero. */
export function formatNumber(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return MISSING
  return value
    .toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
    .replace('-', '−')
}

export function withUnit(value: number | null, unit: string, digits = 1): string {
  return value === null ? MISSING : `${formatNumber(value, digits)} ${unit}`
}

export function formatDelta(value: number | null, digits = 1): string {
  if (value === null) return MISSING
  const rounded = Number(value.toFixed(digits))
  if (rounded === 0) return formatNumber(0, digits)
  return `${rounded > 0 ? '+' : ''}${formatNumber(rounded, digits)}`
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

import type { JobStatus } from '../types/api'

/** Label and colour classes for each job state. */
export const STATUS: Record<JobStatus, [string, string]> = {
  queued: ['Queued', 'border-cyan text-cyan'],
  running: ['Analyzing', 'border-cyan text-cyan'],
  succeeded: ['Complete', 'border-ok text-ok'],
  failed: ['Failed', 'border-bad text-bad'],
}

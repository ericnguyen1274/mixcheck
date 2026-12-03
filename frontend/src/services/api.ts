import type {
  Comparison,
  ComparisonSummary,
  HistoryItem,
  Job,
  JobStatus,
  Lyrics,
  LyricsJob,
  LyricsRequest,
  LyricsTextResult,
  Page,
  SongHit,
  Result,
  Stats,
  Track,
  TrackWithAnalysis,
  User,
  Visualization,
  YoutubeVideo,
} from '../types/api'

const BASE = '/api/v1'
const TOKEN_KEY = 'mixcheck.token'
export const SIGNED_OUT = 'mixcheck:signed-out'

// sessionStorage can throw when storage is blocked; the token then lives in memory only.
let memoryToken: string | null = null

export const token = {
  get(): string | null {
    try {
      return sessionStorage.getItem(TOKEN_KEY) ?? memoryToken
    } catch {
      return memoryToken
    }
  },
  set(value: string | null) {
    memoryToken = value
    try {
      if (value) sessionStorage.setItem(TOKEN_KEY, value)
      else sessionStorage.removeItem(TOKEN_KEY)
    } catch {
      /* memory only */
    }
  },
}

export class ApiError extends Error {
  status: number
  code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: { location: string[]; message: string }[] }
}

export function toApiError(status: number, body: unknown): ApiError {
  const error = (body as ErrorEnvelope | null)?.error
  let message = error?.message ?? `Request failed (${status || 'network error'}).`
  if (error?.code === 'validation_error' && Array.isArray(error.details)) {
    message = error.details
      .map((item) => `${item.location.at(-1)}: ${item.message.replace('Value error, ', '')}`)
      .join('. ')
  }
  return new ApiError(status, error?.code ?? 'network_error', message)
}

function signOutIfExpired(error: ApiError) {
  if (error.status === 401 && error.code === 'unauthorized') {
    token.set(null)
    window.dispatchEvent(new Event(SIGNED_OUT))
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  const current = token.get()
  if (current) headers.Authorization = `Bearer ${current}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let response: Response
  try {
    response = await fetch(BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'network_error', 'Cannot reach the server.')
  }
  if (response.status === 204) return undefined as T
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const error = toApiError(response.status, data)
    signOutIfExpired(error)
    throw error
  }
  return data as T
}

/** XMLHttpRequest is used because fetch cannot report upload progress. */
function upload(file: File, title: string, onProgress: (fraction: number) => void): Promise<Track> {
  return new Promise((resolve, reject) => {
    const form = new FormData()
    form.append('file', file)
    if (title.trim()) form.append('title', title.trim())
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${BASE}/tracks`)
    const current = token.get()
    if (current) xhr.setRequestHeader('Authorization', `Bearer ${current}`)
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total)
    }
    xhr.onload = () => {
      let data: unknown = null
      try {
        data = JSON.parse(xhr.responseText)
      } catch {
        /* handled below */
      }
      if (xhr.status === 201 && data) resolve(data as Track)
      else {
        const error = toApiError(xhr.status, data)
        signOutIfExpired(error)
        reject(error)
      }
    }
    xhr.onerror = () => reject(new ApiError(0, 'network_error', 'The upload was interrupted.'))
    xhr.send(form)
  })
}

const page = (limit: number, offset: number) => `limit=${limit}&offset=${offset}`

export const api = {
  register: (email: string, password: string, display_name: string) =>
    request<User>('POST', '/auth/register', { email, password, display_name }),
  login: (email: string, password: string) =>
    request<{ access_token: string }>('POST', '/auth/login', { email, password }),
  me: () => request<User>('GET', '/users/me'),
  updateProfile: (display_name: string) => request<User>('PATCH', '/users/me', { display_name }),
  changePassword: (current_password: string, new_password: string) =>
    request<void>('PUT', '/users/me/password', { current_password, new_password }),
  stats: () => request<Stats>('GET', '/users/me/stats'),

  upload,
  tracks: (limit = 10, offset = 0) =>
    request<Page<TrackWithAnalysis>>('GET', `/tracks?${page(limit, offset)}`),
  track: (id: string) => request<TrackWithAnalysis>('GET', `/tracks/${encodeURIComponent(id)}`),
  deleteTrack: (id: string) => request<void>('DELETE', `/tracks/${encodeURIComponent(id)}`),
  playbackUrl: (id: string) =>
    request<{ url: string }>('POST', `/tracks/${encodeURIComponent(id)}/playback-url`),

  analyze: (trackId: string) =>
    request<Job>('POST', `/tracks/${encodeURIComponent(trackId)}/analyses`),
  history: (options: { limit?: number; offset?: number; status?: JobStatus; trackId?: string }) => {
    const query = new URLSearchParams()
    query.set('limit', String(options.limit ?? 20))
    query.set('offset', String(options.offset ?? 0))
    if (options.status) query.set('status', options.status)
    if (options.trackId) query.set('track_id', options.trackId)
    return request<Page<HistoryItem>>('GET', `/analyses?${query}`)
  },
  result: (jobId: string) => request<Result>('GET', `/analyses/${jobId}/result`),
  visualization: (jobId: string) =>
    request<Visualization>('GET', `/analyses/${jobId}/visualization`),

  lyrics: (trackId: string) =>
    request<Lyrics>('GET', `/tracks/${encodeURIComponent(trackId)}/lyrics`),
  startLyrics: (trackId: string, body: LyricsRequest) =>
    request<LyricsJob>('POST', `/tracks/${encodeURIComponent(trackId)}/lyrics`, body),

  youtube: (url: string) => request<YoutubeVideo>('POST', '/youtube/extract', { url }),
  translateText: (target_language: string, lyrics: string) =>
    request<LyricsTextResult>('POST', '/lyrics/translate', { target_language, lyrics }),

  songs: (q: string) => request<SongHit[]>('GET', `/lyrics/search?q=${encodeURIComponent(q)}`),

  compare: (job_a_id: string, job_b_id: string) =>
    request<Comparison>('POST', '/comparisons', { job_a_id, job_b_id }),
  comparisons: () => request<Page<ComparisonSummary>>('GET', `/comparisons?${page(50, 0)}`),
  comparison: (id: string) => request<Comparison>('GET', `/comparisons/${encodeURIComponent(id)}`),
  deleteComparison: (id: string) => request<void>('DELETE', `/comparisons/${id}`),
}

// Mirrors the API's response models (see /docs on the running backend).

export interface User {
  id: string
  email: string
  display_name: string
  created_at: string
}

export interface Stats {
  track_count: number
  analyzed_track_count: number
  active_job_count: number
  comparison_count: number
  storage_bytes: number
  limits: { max_upload_bytes: number; max_duration_seconds: number; quota_bytes: number }
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export type JobStatus = 'queued' | 'running' | 'succeeded' | 'failed'

export interface Job {
  id: string
  track_id: string
  status: JobStatus
  attempts: number
  error_code: string | null
  error_message: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface ResultSummary {
  job_id: string
  bpm: number | null
  key: string | null
  key_confidence: number | null
  integrated_lufs: number | null
}

export interface Track {
  id: string
  title: string
  original_filename: string
  file_format: 'mp3' | 'wav' | 'flac'
  size_bytes: number
  sha256: string
  duration_seconds: number
  sample_rate_hz: number
  channel_count: number
  created_at: string
}

export interface TrackWithAnalysis extends Track {
  latest_job: Job | null
  latest_result: ResultSummary | null
}

export interface HistoryItem extends Job {
  track_title: string
  summary: ResultSummary | null
}

export interface Result {
  job_id: string
  track_id: string
  track_title: string
  analyzer_version: string
  created_at: string
  duration_seconds: number
  sample_rate_hz: number
  channel_count: number
  rms_amplitude: number
  rms_dbfs: number | null
  sample_peak_amplitude: number
  sample_peak_dbfs: number | null
  true_peak_dbtp: number | null
  integrated_lufs: number | null
  bpm: number | null
  bpm_candidates: { bpm: number; strength: number }[]
  key: string | null
  key_confidence: number | null
  key_candidates: { name: string; score: number }[]
  spectral_centroid_hz: number | null
  spectral_bandwidth_hz: number | null
  zero_crossing_rate: number
  bass_ratio: number | null
  mid_ratio: number | null
  treble_ratio: number | null
  warnings: string[]
}

export interface Visualization {
  duration_seconds: number
  waveform_peaks: number[]
  frequencies_hz: number[]
  spectrum_db: number[]
  /** Time columns, each holding one dB value per frequency (low to high). */
  spectrogram_db: number[][]
}

export type DifferenceKey =
  | 'bpm'
  | 'duration_seconds'
  | 'integrated_lufs'
  | 'rms_dbfs'
  | 'sample_peak_dbfs'
  | 'true_peak_dbtp'
  | 'spectral_centroid_hz'
  | 'spectral_bandwidth_hz'
  | 'zero_crossing_rate'
  | 'bass_ratio'
  | 'mid_ratio'
  | 'treble_ratio'

export interface Comparison {
  id: string
  created_at: string
  a: Result
  b: Result
  differences: Record<DifferenceKey, number | null>
  warnings: string[]
}

export interface ComparisonSummary {
  id: string
  created_at: string
  job_a_id: string
  job_b_id: string
  track_a_title: string
  track_b_title: string
}

export interface LyricsJob {
  id: string
  track_id: string
  target_language: string
  status: JobStatus
  error_code: string | null
  error_message: string | null
  created_at: string
}

export interface SlangNote {
  term: string
  meaning: string
  meaning_en: string
  in_dictionary: boolean
}

export interface DictionaryMatch {
  term: string
  heard: string
  line: number
  language: string
  common_word: boolean
  definitions: {
    source: 'custom' | 'mixcheck' | 'wiktionary'
    en: string | null
    vi: string | null
  }[]
  url: string | null
}

export interface LyricsResult {
  job_id: string
  target_language: string
  source: 'transcribed' | 'user'
  transcript_language: string | null
  speech_model: string | null
  segments: { start: number | null; end: number | null; text: string }[]
  dictionary: DictionaryMatch[]
  translation: {
    detected_language: string
    summary: string
    lines: string[]
    missing_lines: number
    slang: SlangNote[]
    model: string
  } | null
  notice: string | null
  created_at: string
}

export interface Lyrics {
  job: LyricsJob | null
  result: LyricsResult | null
}

export interface LyricsRequest {
  target_language: string
  lyrics?: string
  listen_again?: boolean
}

export interface YoutubeVideo {
  video_id: string
  url: string
  title: string
  channel: string
  thumbnail: string | null
  duration_seconds: number | null
  published_at: string | null
  live: boolean
}

export interface LyricsTextResult {
  target_language: string
  segments: LyricsResult['segments']
  dictionary: DictionaryMatch[]
  translation: LyricsResult['translation']
  notice: string | null
}

export interface SongHit {
  title: string
  artist: string
  url: string
}

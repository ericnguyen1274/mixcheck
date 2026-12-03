# API reference

Generated from the OpenAPI schema by `scripts/generate_api_docs.py`; do not edit by hand.
Interactive documentation is served by a running API at http://localhost:8000/docs.

Send `Authorization: Bearer <access_token>` on every request except registration, login,
health checks and signed audio URLs. Errors share one shape:

```json
{"error": {"code": "not_found", "message": "...", "details": null, "request_id": "..."}}
```

## Endpoints

### `GET /api/v1/health/live`

Is the process running?

- Responses: 200 HealthResponse

### `GET /api/v1/health/ready`

Is the database reachable and migrated?

- Responses: 200 HealthResponse, 503

### `POST /api/v1/auth/register`

Register

- Body: RegisterRequest
- Responses: 201 UserOut, 409, 422, 429

### `POST /api/v1/auth/login`

Login

- Body: LoginRequest
- Responses: 200 TokenResponse, 401, 422, 429

### `GET /api/v1/users/me`

Me

- Responses: 200 UserOut, 401

### `PATCH /api/v1/users/me`

Update Me

- Body: ProfileUpdate
- Responses: 200 UserOut, 401, 422

### `PUT /api/v1/users/me/password`

Change Password

- Body: PasswordChange
- Responses: 204, 401, 422, 429

### `GET /api/v1/users/me/stats`

My Stats

- Responses: 200 UserStats, 401

### `POST /api/v1/tracks`

Upload an MP3, WAV or FLAC file

- Body (multipart/form-data): `file` (required), `title` (optional)
- Responses: 201 TrackOut, 401, 413, 415, 422

### `GET /api/v1/tracks`

List Tracks

- Parameters: `limit` (query), `offset` (query)
- Responses: 200 Page_TrackWithAnalysis_, 401, 422

### `GET /api/v1/tracks/{track_id}`

Get Track

- Parameters: `track_id` (path, required)
- Responses: 200 TrackWithAnalysis, 401, 404, 422

### `DELETE /api/v1/tracks/{track_id}`

Delete Track

- Parameters: `track_id` (path, required)
- Responses: 204, 401, 404, 422

### `POST /api/v1/tracks/{track_id}/playback-url`

Playback Url

- Parameters: `track_id` (path, required)
- Responses: 200 PlaybackUrl, 401, 404, 422

### `GET /api/v1/tracks/{track_id}/audio`

Stream audio using a signed playback URL (supports Range requests)

- Parameters: `track_id` (path, required), `token` (query, required)
- Responses: 200, 206, 401, 404, 422

### `POST /api/v1/tracks/{track_id}/analyses`

Queue an analysis

- Parameters: `track_id` (path, required)
- Responses: 202 JobOut, 401, 404, 409, 422

### `GET /api/v1/analyses`

History

- Parameters: `track_id` (query), `status` (query), `limit` (query), `offset` (query)
- Responses: 200 Page_HistoryItem_, 401, 422

### `GET /api/v1/analyses/{job_id}`

Job Status

- Parameters: `job_id` (path, required)
- Responses: 200 JobOut, 401, 404, 422

### `GET /api/v1/analyses/{job_id}/result`

Result

- Parameters: `job_id` (path, required)
- Responses: 200 ResultOut, 401, 404, 409, 422

### `GET /api/v1/analyses/{job_id}/visualization`

Waveform peaks, average spectrum and spectrogram

- Parameters: `job_id` (path, required)
- Responses: 200, 401, 404, 409, 422

### `POST /api/v1/comparisons`

Create

- Body: ComparisonCreate
- Responses: 201 ComparisonOut, 401, 200, 404, 409, 422

### `GET /api/v1/comparisons`

List Comparisons

- Parameters: `limit` (query), `offset` (query)
- Responses: 200 Page_ComparisonSummary_, 401, 422

### `GET /api/v1/comparisons/{comparison_id}`

Get Comparison

- Parameters: `comparison_id` (path, required)
- Responses: 200 ComparisonOut, 401, 404, 422

### `DELETE /api/v1/comparisons/{comparison_id}`

Delete Comparison

- Parameters: `comparison_id` (path, required)
- Responses: 204, 401, 404, 422

### `POST /api/v1/tracks/{track_id}/lyrics`

Queue lyrics transcription and translation

- Parameters: `track_id` (path, required)
- Body: LyricsRequest
- Responses: 202 LyricsJobOut, 401, 404, 409, 422

### `GET /api/v1/tracks/{track_id}/lyrics`

Lyrics, translation and slang notes

- Parameters: `track_id` (path, required)
- Responses: 200 LyricsOut, 401, 404, 422

### `POST /api/v1/lyrics/translate`

No audio needed. Waits for the answer, so it can take up to a minute.

- Body: LyricsTextRequest
- Responses: 200 LyricsTextResult, 401, 422, 429

### `GET /api/v1/lyrics/search`

Find a song's page on Genius (links only; no lyrics)

- Parameters: `q` (query, required)
- Responses: 200 list of SongHit, 401, 429, 503, 422

### `POST /api/v1/youtube/extract`

Details only. MixCheck does not download audio from YouTube.

- Body: YoutubeRequest
- Responses: 200 YoutubeVideo, 401, 404, 422, 429, 503

## Models

### ComparisonCreate

| Field | Type | Required |
|---|---|---|
| `job_a_id` | uuid | yes |
| `job_b_id` | uuid | yes |

### ComparisonOut

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `created_at` | date-time | yes |
| `a` | ResultOut | yes |
| `b` | ResultOut | yes |
| `differences` | object | yes |
| `warnings` | list of string | yes |

### ComparisonSummary

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `created_at` | date-time | yes |
| `job_a_id` | uuid | yes |
| `job_b_id` | uuid | yes |
| `track_a_title` | string | yes |
| `track_b_title` | string | yes |

### Definition

| Field | Type | Required |
|---|---|---|
| `source` | `custom` / `mixcheck` / `wiktionary` | yes |
| `en` | string or null | yes |
| `vi` | string or null | yes |

### DictionaryMatch

| Field | Type | Required |
|---|---|---|
| `term` | string | yes |
| `heard` | string | yes |
| `line` | integer | yes |
| `language` | string | yes |
| `common_word` | boolean | yes |
| `definitions` | list of Definition | yes |
| `url` | string or null | yes |

### ErrorBody

| Field | Type | Required |
|---|---|---|
| `code` | string | yes |
| `message` | string | yes |
| `details` | object | no |
| `request_id` | string or null | no |

### ErrorResponse

| Field | Type | Required |
|---|---|---|
| `error` | ErrorBody | yes |

### HTTPValidationError

| Field | Type | Required |
|---|---|---|
| `detail` | list of ValidationError | no |

### HealthResponse

| Field | Type | Required |
|---|---|---|
| `status` | string | no |

### HistoryItem

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `track_id` | uuid | yes |
| `status` | string | yes |
| `attempts` | integer | yes |
| `error_code` | string or null | yes |
| `error_message` | string or null | yes |
| `created_at` | date-time | yes |
| `started_at` | date-time or null | yes |
| `finished_at` | date-time or null | yes |
| `track_title` | string | yes |
| `summary` | ResultSummary or null | no |

### JobOut

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `track_id` | uuid | yes |
| `status` | string | yes |
| `attempts` | integer | yes |
| `error_code` | string or null | yes |
| `error_message` | string or null | yes |
| `created_at` | date-time | yes |
| `started_at` | date-time or null | yes |
| `finished_at` | date-time or null | yes |

### KeyCandidate

| Field | Type | Required |
|---|---|---|
| `tonic` | integer | yes |
| `mode` | string | yes |
| `name` | string | yes |
| `score` | number | yes |

### Limits

| Field | Type | Required |
|---|---|---|
| `max_upload_bytes` | integer | yes |
| `max_duration_seconds` | integer | yes |
| `quota_bytes` | integer | yes |

### LoginRequest

| Field | Type | Required |
|---|---|---|
| `email` | string | yes |
| `password` | string | yes |

### LyricsJobOut

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `track_id` | uuid | yes |
| `target_language` | string | yes |
| `status` | string | yes |
| `error_code` | string or null | yes |
| `error_message` | string or null | yes |
| `created_at` | date-time | yes |

### LyricsOut

| Field | Type | Required |
|---|---|---|
| `job` | LyricsJobOut or null | yes |
| `result` | LyricsResult or null | yes |

### LyricsRequest

| Field | Type | Required |
|---|---|---|
| `target_language` | string | yes |
| `lyrics` | string or null | no |
| `listen_again` | boolean | no |

### LyricsResult

| Field | Type | Required |
|---|---|---|
| `job_id` | uuid | yes |
| `target_language` | string | yes |
| `source` | `transcribed` / `user` | yes |
| `transcript_language` | string or null | yes |
| `speech_model` | string or null | yes |
| `segments` | list of LyricsSegment | yes |
| `dictionary` | list of DictionaryMatch | no |
| `translation` | Translation or null | yes |
| `notice` | string or null | yes |
| `created_at` | date-time | yes |

### LyricsSegment

| Field | Type | Required |
|---|---|---|
| `start` | number or null | yes |
| `end` | number or null | yes |
| `text` | string | yes |

### LyricsTextRequest

| Field | Type | Required |
|---|---|---|
| `target_language` | string | yes |
| `lyrics` | string | yes |

### LyricsTextResult

| Field | Type | Required |
|---|---|---|
| `target_language` | string | yes |
| `segments` | list of LyricsSegment | yes |
| `dictionary` | list of DictionaryMatch | yes |
| `translation` | Translation or null | yes |
| `notice` | string or null | yes |

### Page_ComparisonSummary_

| Field | Type | Required |
|---|---|---|
| `items` | list of ComparisonSummary | yes |
| `total` | integer | yes |
| `limit` | integer | yes |
| `offset` | integer | yes |

### Page_HistoryItem_

| Field | Type | Required |
|---|---|---|
| `items` | list of HistoryItem | yes |
| `total` | integer | yes |
| `limit` | integer | yes |
| `offset` | integer | yes |

### Page_TrackWithAnalysis_

| Field | Type | Required |
|---|---|---|
| `items` | list of TrackWithAnalysis | yes |
| `total` | integer | yes |
| `limit` | integer | yes |
| `offset` | integer | yes |

### PasswordChange

| Field | Type | Required |
|---|---|---|
| `current_password` | string | yes |
| `new_password` | string | yes |

### PlaybackUrl

| Field | Type | Required |
|---|---|---|
| `url` | string | yes |
| `expires_in` | integer | yes |

### ProfileUpdate

| Field | Type | Required |
|---|---|---|
| `display_name` | string | yes |

### RegisterRequest

| Field | Type | Required |
|---|---|---|
| `email` | string | yes |
| `password` | string | yes |
| `display_name` | string | yes |

### ResultOut

| Field | Type | Required |
|---|---|---|
| `job_id` | uuid | yes |
| `track_id` | uuid | yes |
| `track_title` | string | yes |
| `analyzer_version` | string | yes |
| `parameters` | object | yes |
| `created_at` | date-time | yes |
| `duration_seconds` | number | yes |
| `sample_rate_hz` | integer | yes |
| `channel_count` | integer | yes |
| `rms_amplitude` | number | yes |
| `rms_dbfs` | number or null | yes |
| `sample_peak_amplitude` | number | yes |
| `sample_peak_dbfs` | number or null | yes |
| `true_peak_dbtp` | number or null | yes |
| `integrated_lufs` | number or null | yes |
| `bpm` | number or null | yes |
| `bpm_candidates` | list of TempoCandidate | yes |
| `key` | string or null | yes |
| `key_tonic` | integer or null | yes |
| `key_mode` | string or null | yes |
| `key_confidence` | number or null | yes |
| `key_candidates` | list of KeyCandidate | yes |
| `spectral_centroid_hz` | number or null | yes |
| `spectral_bandwidth_hz` | number or null | yes |
| `zero_crossing_rate` | number | yes |
| `bass_ratio` | number or null | yes |
| `mid_ratio` | number or null | yes |
| `treble_ratio` | number or null | yes |
| `warnings` | list of string | yes |

### ResultSummary

| Field | Type | Required |
|---|---|---|
| `job_id` | uuid | yes |
| `bpm` | number or null | yes |
| `key` | string or null | yes |
| `key_confidence` | number or null | yes |
| `integrated_lufs` | number or null | yes |

### SlangNote

| Field | Type | Required |
|---|---|---|
| `term` | string | yes |
| `meaning` | string | yes |
| `meaning_en` | string | no |
| `in_dictionary` | boolean | no |

### SongHit

| Field | Type | Required |
|---|---|---|
| `title` | string | yes |
| `artist` | string | yes |
| `url` | string | yes |

### TempoCandidate

| Field | Type | Required |
|---|---|---|
| `bpm` | number | yes |
| `strength` | number | yes |

### TokenResponse

| Field | Type | Required |
|---|---|---|
| `access_token` | string | yes |
| `token_type` | string | no |
| `expires_in` | integer | yes |

### TrackOut

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `title` | string | yes |
| `original_filename` | string | yes |
| `file_format` | string | yes |
| `size_bytes` | integer | yes |
| `sha256` | string | yes |
| `duration_seconds` | number | yes |
| `sample_rate_hz` | integer | yes |
| `channel_count` | integer | yes |
| `created_at` | date-time | yes |

### TrackWithAnalysis

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `title` | string | yes |
| `original_filename` | string | yes |
| `file_format` | string | yes |
| `size_bytes` | integer | yes |
| `sha256` | string | yes |
| `duration_seconds` | number | yes |
| `sample_rate_hz` | integer | yes |
| `channel_count` | integer | yes |
| `created_at` | date-time | yes |
| `latest_job` | JobOut or null | no |
| `latest_result` | ResultSummary or null | no |

### Translation

| Field | Type | Required |
|---|---|---|
| `detected_language` | string | yes |
| `summary` | string | yes |
| `lines` | list of string | yes |
| `missing_lines` | integer | yes |
| `slang` | list of SlangNote | yes |
| `model` | string | yes |

### UserOut

| Field | Type | Required |
|---|---|---|
| `id` | uuid | yes |
| `email` | string | yes |
| `display_name` | string | yes |
| `created_at` | date-time | yes |

### UserStats

| Field | Type | Required |
|---|---|---|
| `track_count` | integer | yes |
| `analyzed_track_count` | integer | yes |
| `active_job_count` | integer | yes |
| `comparison_count` | integer | yes |
| `storage_bytes` | integer | yes |
| `limits` | Limits | yes |

### ValidationError

| Field | Type | Required |
|---|---|---|
| `loc` | list of string or integer | yes |
| `msg` | string | yes |
| `type` | string | yes |
| `input` | object | no |
| `ctx` | object | no |

### YoutubeRequest

| Field | Type | Required |
|---|---|---|
| `url` | string | yes |

### YoutubeVideo

| Field | Type | Required |
|---|---|---|
| `video_id` | string | yes |
| `url` | string | yes |
| `title` | string | yes |
| `channel` | string | yes |
| `thumbnail` | string or null | yes |
| `duration_seconds` | integer or null | yes |
| `published_at` | string or null | yes |
| `live` | boolean | yes |

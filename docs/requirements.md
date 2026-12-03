# MixCheck requirements

## 1. Product

MixCheck measures uploaded audio and lets a user compare tracks. It reports measurements
and estimates. It does **not** judge whether a mix is good or "professional".

"AI-assisted" caveat: the MVP uses signal processing (DSP), not a trained model. Public copy
should say "audio analysis" until a model-based feature exists.

## 2. Scope

**In the MVP:** accounts, upload (MP3/WAV/FLAC), background analysis, playback, waveform,
spectrogram, frequency spectrum, two-track comparison, history, deletion, settings.

**Not in the MVP:** password reset and email verification, refresh tokens, social login,
sharing, teams, billing, stem separation, mix recommendations, reference-track libraries,
object storage, Redis/Celery.

## 3. Functional requirements

| ID | Requirement | Phase |
|---|---|---|
| AUTH-1 | Register with email, password (min 10 characters) and display name | 3 |
| AUTH-2 | Log in and receive a short-lived JWT access token | 3 |
| AUTH-3 | View and edit profile; changing the password invalidates older tokens | 3 |
| AUTH-4 | A user can only see their own data; another user's resource returns 404 | 3, 5 |
| UP-1 | Upload one MP3, WAV or FLAC file per request | 3 |
| UP-2 | Reject by size, content signature, duration, channels, sample rate, or failed decode | 3 |
| UP-3 | Store files under server-generated names; the client filename is display text only | 3 |
| UP-4 | Store metadata: format, size, SHA-256, duration, sample rate, channels | 3 |
| UP-5 | A failed upload leaves no database row and no file (orphans from crashes are swept) | 3 |
| AN-1 | Start analysis; at most one active job per track | 5 |
| AN-2 | Job states: `queued`, `running`, `succeeded`, `failed`, with a safe error code | 5 |
| AN-3 | Re-analysis creates a new job; earlier results are kept | 5 |
| AN-4 | Every result records the analyzer version and parameters | 4 |
| VIS-1 | Playback with seeking, and an interactive waveform | 7 |
| VIS-2 | Spectrogram and frequency spectrum computed by the backend | 4, 7 |
| CMP-1 | Compare the results of two different tracks owned by the user; delta is B minus A | 5, 7 |
| CMP-2 | Warn when the two results come from different analyzer versions | 5, 7 |
| HIS-1 | Paginated analysis history; open any past result | 5, 6 |
| DEL-1 | Deleting a track removes its jobs, results, comparisons and files | 3, 5 |

### Sources (added after the first release)

| ID | Requirement |
|---|---|
| SRC-1 | One Analyze page offers uploading a beat, bringing lyrics, or pasting a YouTube link |
| SRC-2 | A YouTube link gives the video's details through the official API; no audio is downloaded |
| SRC-3 | Lyrics can be translated without audio, with slang dictionary matches |
| SRC-4 | Link suggestions come from earlier lookups, using a Trie |
| SRC-5 | Song search returns links to Genius; lyrics are never copied from other sites |

### Lyrics (added after the first release)

| ID | Requirement |
|---|---|
| LYR-1 | Transcribe vocals locally; report when no lyrics are detected |
| LYR-2 | Accept typed or pasted lyrics instead of the transcript |
| LYR-3 | Translate into a language chosen in the application and explain slang |
| LYR-4 | Show slang meanings from built-in, user and Wiktionary dictionaries, with their source, and give them to the translator |
| LYR-5 | Keep the words when translation is unavailable, and say why |

## 4. Upload limits (configurable defaults)

| Limit | Default | Reason |
|---|---|---|
| File size | 200 MB | A 10-minute 24-bit/44.1 kHz stereo WAV is about 159 MB |
| Duration | 10 minutes | Bounds decoded memory and processing time |
| Channels | 1 or 2 | Surround analysis needs different definitions |
| Sample rate | 8 kHz to 192 kHz | Covers normal music sources |
| Storage per user | 2 GB total | Protects local disk |

A file can pass the duration limit and still exceed the size limit (long, high-resolution WAV).

## 5. Measurements and their limits

Parameters are recorded with every result and tested in `backend/tests/unit/test_analyzers.py`.
`null` means "not measurable", never zero. The Phase columns show when each item was built.

| Measurement | Definition | Limitations |
|---|---|---|
| Duration | Decoded samples / sample rate | MP3 encoder padding can add some milliseconds |
| Sample rate, channels | From the uploaded file | A high rate does not prove high-resolution content |
| RMS | Root mean square over all samples and channels; stored linear, shown in dBFS | Not perceived loudness; silence has no dB value |
| Sample peak | Largest absolute decoded sample | Misses inter-sample peaks; lossy or float files can exceed 0 dBFS |
| True peak (dBTP) | Oversampled peak from FFmpeg `ebur128` | An approximation that depends on the oversampling filter |
| Integrated loudness (LUFS) | ITU-R BS.1770 gated loudness from FFmpeg `ebur128` | Unavailable for silence or audio under 400 ms; differs from RMS because it is frequency-weighted and gated |
| BPM | librosa onset-strength tempo estimate | Half/double-time errors are common (70 vs 140); unreliable with sparse drums or tempo changes. Alternatives are shown |
| Key | Chroma averaged over the track, correlated with 24 major/minor key profiles | Confuses relative and neighbouring keys; ignores modulation and modes; weak on drum-only or atonal audio; 808 slides and detuning hurt it |
| Key confidence | Heuristic from the margin between the best candidates, 0 to 1 | **Not a probability** of being correct. Top candidates are shown |
| Spectral centroid | Energy-weighted mean frequency, averaged over non-silent frames | Loosely tracks "brightness"; depends on arrangement |
| Spectral bandwidth | Spread around the centroid, same frames | Not stereo width and not a quality score |
| Zero-crossing rate | Fraction of adjacent samples that change sign | Mostly reflects noise and high-frequency content |
| Band distribution | Share of spectral power: bass 20-250 Hz, mid 250-4000 Hz, treble 4000-20000 Hz | Boundaries are a convention; shares are relative, so one band rising lowers the others |

Analysis rules:

- Level and loudness measurements use the original sample rate and channels.
- Spectral measurements use 44.1 kHz and average the **power** of each channel, which avoids
  cancelling out-of-phase stereo content. A source below 44.1 kHz has no content above its
  own Nyquist frequency, whatever the resampled rate.
- Tempo and key use a 22.05 kHz mono signal. Mono downmixing can cancel out-of-phase content.
- Lossy encoding changes peaks and high-frequency content, so an MP3 and a WAV of the same
  song will not match exactly.

## 6. API surface (`/api/v1`)

Field-level reference: [api.md](api.md).

| Method and path | Purpose | Success |
|---|---|---|
| `POST /auth/register` | Create account | 201 |
| `POST /auth/login` | Get access token | 200 |
| `GET /users/me`, `PATCH /users/me` | Read or edit profile | 200 |
| `GET /users/me/stats` | Counts, storage used and upload limits | 200 |
| `PUT /users/me/password` | Change password | 204 |
| `POST /tracks` | Upload (multipart) | 201 |
| `GET /tracks` | List, paginated | 200 |
| `GET /tracks/{track_id}` | Track metadata and latest job | 200 |
| `DELETE /tracks/{track_id}` | Delete track and records | 204 |
| `POST /tracks/{track_id}/playback-url` | Short-lived signed audio URL | 200 |
| `GET /tracks/{track_id}/audio?token=` | Stream audio, supports `Range` | 200 / 206 |
| `POST /tracks/{track_id}/analyses` | Start analysis | 202 |
| `GET /analyses` | History, paginated, filter by track or status | 200 |
| `GET /analyses/{job_id}` | Job status | 200 |
| `GET /analyses/{job_id}/result` | Measurements | 200 |
| `GET /analyses/{job_id}/visualization` | Waveform peaks, spectrum, spectrogram | 200 |
| `POST /tracks/{track_id}/lyrics` | Queue transcription and translation | 202 |
| `GET /tracks/{track_id}/lyrics` | Latest lyrics job and result | 200 |
| `POST /youtube/extract` | Details of a YouTube video | 200 |
| `GET /lyrics/search` | Find a song's page on Genius (links only) | 200 |
| `POST /lyrics/translate` | Translate supplied lyrics, waits for the answer | 200 |
| `POST /comparisons` | Compare two results (existing pair is returned) | 201 / 200 |
| `GET /comparisons`, `GET /comparisons/{id}` | List or read | 200 |
| `DELETE /comparisons/{id}` | Remove | 204 |
| `GET /health/live`, `GET /health/ready` | Health checks | 200 / 503 |

Pagination: `?limit=20&offset=0` (limit at most 100), response `{items, total, limit, offset}`.

Errors always look like this:

```json
{"error": {"code": "analysis_already_active", "message": "This track is already being analyzed.",
           "details": null, "request_id": "..."}}
```

| Status | Used for |
|---|---|
| 400 | Malformed request |
| 401 | Missing, invalid or expired credentials |
| 404 | Not found, or owned by someone else |
| 409 | Duplicate email, active job exists, result not ready |
| 413 | File too large or storage quota exceeded |
| 415 | Unsupported format |
| 422 | Validation failure, corrupt audio, limits exceeded |
| 429 | Too many login or registration attempts |
| 500 | Unexpected error (no internals exposed) |
| 503 | Dependency unavailable |

## 7. Non-functional requirements

- Configuration from environment variables; no credentials in the repository.
- Uploads are streamed to disk, never read whole into memory.
- API requests never run audio analysis.
- Structured logs with request and job IDs; never log passwords or tokens.
- Test audio is generated by code (sine waves, click tracks, chords, noise, silence),
  so there are no licensing concerns.
- Unit tests for analyzers use stated tolerances; API tests run against real PostgreSQL.
- Responsive dark UI with keyboard-accessible controls.

## 8. Pages

Dashboard, Upload Track, Track Analysis, Track Comparison, Analysis History,
Settings (profile and password), plus Login and Register.

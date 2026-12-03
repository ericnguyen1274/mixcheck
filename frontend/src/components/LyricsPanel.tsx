import { useState, type FormEvent } from 'react'
import { useAsync, useInterval } from '../hooks/useAsync'
import { api } from '../services/api'
import type { DictionaryMatch, LyricsRequest, LyricsResult } from '../types/api'
import { formatDuration } from '../utils/format'
import { LANGUAGES, saveLanguage, savedLanguage } from '../utils/languages'
import { languageName, NOTICES } from '../utils/lyrics'
import { ErrorNote, Loading, StatusBadge } from './ui'

export type Shown = Pick<
  LyricsResult,
  'target_language' | 'source' | 'speech_model' | 'segments' | 'dictionary' | 'translation'
>

export function Translated({ result }: { result: Shown }) {
  const translation = result.translation
  return (
    <>
      {translation && (
        <div className="rounded-2xl border border-line bg-well p-4">
          <h3 className="font-semibold text-lilac">
            What it is about · {languageName(result.target_language)}
          </h3>
          <p className="mt-2 leading-relaxed">{translation.summary}</p>
          <p className="mt-2 text-xs text-muted">Original: {translation.detected_language}</p>
        </div>
      )}
      <ol
        aria-label="Lyrics"
        className="flex max-h-[32rem] flex-col divide-y divide-line overflow-y-auto"
      >
        {result.segments.map((segment, i) => (
          <li key={i} className="grid gap-1 py-2 sm:grid-cols-[3.5rem_1fr_1fr] sm:gap-4">
            <span className="text-xs text-muted tabular-nums">
              {segment.start === null ? i + 1 : formatDuration(segment.start)}
            </span>
            <span className="break-words">{segment.text}</span>
            {translation && (
              <span className="break-words text-cyan" lang={result.target_language}>
                {translation.lines[i] || '—'}
              </span>
            )}
          </li>
        ))}
      </ol>
      {translation && translation.missing_lines > 0 && (
        <p className="text-orange">{translation.missing_lines} line(s) were not translated.</p>
      )}
      {translation && translation.slang.length > 0 && (
        <div>
          <h3 className="mb-2 font-semibold">Slang and references in this song</h3>
          <dl className="grid gap-3 md:grid-cols-2">
            {translation.slang.map((note) => (
              <div key={note.term} className="rounded-2xl border border-line bg-well p-4">
                <dt className="font-semibold text-pink break-words">{note.term}</dt>
                <dd className="mt-1" lang={result.target_language}>
                  {note.meaning}
                </dd>
                {note.meaning_en && note.meaning_en !== note.meaning && (
                  <dd className="mt-1 text-muted" lang="en">
                    {note.meaning_en}
                  </dd>
                )}
                <dd className="mt-2 text-xs text-muted">
                  {note.in_dictionary
                    ? 'AI explanation, word found in the dictionary'
                    : 'AI explanation, not in the dictionary'}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      <Dictionary matches={result.dictionary} />
      <p className="text-xs text-muted">
        {result.source === 'user'
          ? 'Words entered by you.'
          : `Words heard by speech recognition (Whisper ${result.speech_model}). Expect mistakes, especially with rap over a loud beat.`}
        {translation && ` Translated by ${translation.model}; it can be wrong.`}
      </p>
    </>
  )
}

const SOURCES = { custom: 'Your dictionary', mixcheck: 'MixCheck', wiktionary: 'Wiktionary' }

function Dictionary({ matches }: { matches: DictionaryMatch[] }) {
  if (!matches.length) return null
  return (
    <details className="rounded-2xl border border-line p-4">
      <summary className="cursor-pointer font-semibold">
        Slang dictionary · {matches.length} possible match{matches.length > 1 ? 'es' : ''}
      </summary>
      <p className="mt-2 text-xs text-muted">
        These words can be slang. Whether they are here depends on the line.
      </p>
      <dl className="mt-3 grid gap-3 md:grid-cols-2">
        {matches.map((match) => (
          <div key={`${match.language}:${match.term}`} className="rounded-2xl bg-well p-4">
            <dt className="break-words">
              <span className="font-semibold text-pink">{match.term}</span>
              <span className="text-xs text-muted">
                {' '}
                · {match.language} · line {match.line + 1}
                {match.common_word && ' · also an everyday word'}
              </span>
            </dt>
            {match.definitions.map((definition, i) => (
              <dd key={i} className="mt-2 break-words">
                {definition.en && (
                  <span className="block" lang="en">
                    <b className="text-xs text-muted">EN </b>
                    {definition.en}
                  </span>
                )}
                {definition.vi && (
                  <span className="block" lang="vi">
                    <b className="text-xs text-muted">VI </b>
                    {definition.vi}
                  </span>
                )}
                <span className="text-xs text-muted">{SOURCES[definition.source]}</span>
              </dd>
            ))}
            {match.url && (
              <dd className="mt-2 text-xs">
                <a className="link" href={match.url} target="_blank" rel="noreferrer">
                  Wiktionary page (CC BY-SA 4.0)
                </a>
              </dd>
            )}
          </div>
        ))}
      </dl>
    </details>
  )
}

export function LyricsPanel({ trackId }: { trackId: string }) {
  const lyrics = useAsync(`lyrics:${trackId}`, () => api.lyrics(trackId))
  const [language, setLanguage] = useState(() => savedLanguage() || 'vi')
  const [draft, setDraft] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const job = lyrics.data?.job
  const result = lyrics.data?.result
  const active = job?.status === 'queued' || job?.status === 'running'
  useInterval(lyrics.reload, 3000, active)

  const start = async (options: Omit<LyricsRequest, 'target_language'>) => {
    setSending(true)
    setError(null)
    try {
      saveLanguage(language)
      await api.startLyrics(trackId, { target_language: language, ...options })
      setDraft(null)
      lyrics.reload()
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setSending(false)
    }
  }
  const submitDraft = (event: FormEvent) => {
    event.preventDefault()
    void start({ lyrics: draft ?? '' })
  }
  const busy = active || sending || !lyrics.data
  const hasWords = !!result?.segments.length

  return (
    <section className="card flex flex-col gap-4" aria-labelledby="lyrics-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h2 id="lyrics-title" className="text-lg font-semibold">
            Lyrics and translation
          </h2>
          {job && <StatusBadge status={job.status} />}
        </div>
        <label className="flex items-center gap-2">
          Translate into
          <select
            className="field !w-auto"
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
          >
            {LANGUAGES.map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="flex flex-wrap gap-3">
        <button type="button" className="btn btn-primary" disabled={busy} onClick={() => start({})}>
          {hasWords ? 'Translate these words' : 'Get lyrics'}
        </button>
        {result && (
          <button
            type="button"
            className="btn btn-ghost"
            disabled={busy}
            onClick={() => start({ listen_again: true })}
          >
            Listen again
          </button>
        )}
        <button
          type="button"
          className="btn btn-ghost"
          disabled={busy}
          onClick={() => setDraft(result?.segments.map((s) => s.text).join('\n') ?? '')}
        >
          {hasWords ? 'Edit words' : 'Paste lyrics'}
        </button>
      </div>
      {draft !== null && (
        <form onSubmit={submitDraft} className="flex flex-col gap-3">
          <label>
            Lyrics, one line per row
            <textarea
              className="field mt-1 min-h-56 py-2"
              required
              maxLength={12000}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
            />
          </label>
          <div className="flex flex-wrap gap-3">
            <button type="submit" className="btn btn-primary" disabled={busy || !draft.trim()}>
              Save and translate
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => setDraft(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}
      {error && <ErrorNote message={error} />}
      {lyrics.error && <ErrorNote message={lyrics.error} retry={lyrics.reload} />}
      {active && (
        <Loading
          label={
            job.status === 'queued'
              ? 'Waiting for the worker…'
              : 'Listening and translating. This can take several minutes; the first run also downloads the speech model.'
          }
        />
      )}
      {job?.status === 'failed' && (
        <ErrorNote message={job.error_message ?? 'The lyrics could not be processed.'} />
      )}
      {result?.notice && (
        <p className="rounded-2xl border border-orange/50 bg-orange/10 p-4 text-orange">
          {NOTICES[result.notice] ?? result.notice}
        </p>
      )}
      {result && <Translated result={result} />}
    </section>
  )
}

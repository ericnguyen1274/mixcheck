import { useState, type FormEvent } from 'react'
import { api } from '../services/api'
import type { SongHit } from '../types/api'
import { GENIUS_PROBLEMS } from '../utils/lyrics'
import { LyricsTranslator } from './LyricsTranslator'
import { ErrorNote } from './ui'

/** Lyrics you bring yourself, with a way to find the song's page on Genius. */
export function LyricsFlow() {
  const [query, setQuery] = useState('')
  const [hits, setHits] = useState<SongHit[] | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const search = async (event: FormEvent) => {
    event.preventDefault()
    setProblem(null)
    setBusy(true)
    try {
      setHits(await api.songs(query.trim()))
    } catch (failure) {
      setHits(null)
      const error = failure as Error & { code?: string }
      setProblem((error.code && GENIUS_PROBLEMS[error.code]) || error.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-muted">
        Paste the lyrics of a song, or load a .txt file, to get slang explained and a translation.
        MixCheck does not copy lyrics from websites. To find them, search a song below: you get a
        link to its page on Genius, open it, and copy the words here.
      </p>
      <form onSubmit={search} className="flex flex-wrap items-end gap-3">
        <label className="min-w-60 flex-1">
          Find a song on Genius
          <input
            className="field mt-1"
            maxLength={100}
            placeholder="Song title and artist"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <button type="submit" className="btn btn-ghost" disabled={query.trim().length < 2 || busy}>
          {busy ? 'Searching…' : 'Search'}
        </button>
      </form>
      {problem && <ErrorNote message={problem} />}
      {hits && (
        <ul className="flex flex-col divide-y divide-line rounded-2xl border border-line">
          {hits.length === 0 && <li className="p-3 text-muted">No songs found.</li>}
          {hits.map((hit) => (
            <li key={hit.url} className="flex flex-wrap items-center justify-between gap-2 p-3">
              <span className="min-w-0 break-words">
                {hit.title} <span className="text-muted">· {hit.artist}</span>
              </span>
              <a className="link text-sm" href={hit.url} target="_blank" rel="noreferrer">
                Open on Genius
              </a>
            </li>
          ))}
        </ul>
      )}
      <LyricsTranslator />
    </div>
  )
}

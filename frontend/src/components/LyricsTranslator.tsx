import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { api } from '../services/api'
import type { LyricsTextResult } from '../types/api'
import { LANGUAGES, saveLanguage, savedLanguage } from '../utils/languages'
import { NOTICES } from '../utils/lyrics'
import { Translated, type Shown } from './LyricsPanel'
import { ErrorNote, Loading } from './ui'

const MAX_CHARS = 12000
const MAX_FILE_BYTES = 200 * 1024

/** Lyrics typed, pasted or loaded from a .txt file, then explained and translated. */
export function LyricsTranslator() {
  const [lyrics, setLyrics] = useState('')
  const [language, setLanguage] = useState(() => savedLanguage())
  const [problem, setProblem] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<LyricsTextResult | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  const load = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    if (!/\.txt$/i.test(file.name) || file.size > MAX_FILE_BYTES) {
      setProblem('Choose a .txt file smaller than 200 KB.')
      return
    }
    const text = await file.text()
    if (text.length > MAX_CHARS) {
      setProblem(`That file has more than ${MAX_CHARS} characters. Use a shorter text.`)
      return
    }
    setProblem(null)
    setLyrics(text)
  }

  const translate = async (event: FormEvent) => {
    event.preventDefault()
    setProblem(null)
    setResult(null)
    setBusy(true)
    try {
      setResult(await api.translateText(language, lyrics))
    } catch (failure) {
      setProblem((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const shown: Shown | null = result && { ...result, source: 'user', speech_model: null }

  return (
    <div className="flex flex-col gap-3">
      <form onSubmit={translate} className="flex flex-col gap-3">
        <label>
          Lyrics, one line per row
          <textarea
            className="field mt-1 min-h-40"
            maxLength={MAX_CHARS}
            value={lyrics}
            onChange={(event) => setLyrics(event.target.value)}
            placeholder="Paste the lyrics here, or load a .txt file"
          />
        </label>
        <div className="flex flex-wrap items-end gap-3">
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => fileInput.current?.click()}
            disabled={busy}
          >
            Load a .txt file
          </button>
          <input
            ref={fileInput}
            type="file"
            accept=".txt,text/plain"
            className="sr-only"
            tabIndex={-1}
            aria-label="Lyrics text file"
            onChange={load}
          />
          <label>
            Translate into
            <select
              className="field mt-1"
              value={language}
              onChange={(event) => {
                setLanguage(event.target.value)
                saveLanguage(event.target.value)
              }}
            >
              {LANGUAGES.map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="btn btn-primary" disabled={!lyrics.trim() || busy}>
            {busy ? 'Working…' : 'Translate and explain slang'}
          </button>
        </div>
      </form>
      {problem && <ErrorNote message={problem} />}
      {busy && <Loading label="Translating. This can take up to a minute…" />}
      {result?.notice && (
        <p className="rounded-2xl border border-line bg-well p-4" role="status">
          {NOTICES[result.notice] ?? result.notice}
        </p>
      )}
      {shown && <Translated result={shown} />}
    </div>
  )
}

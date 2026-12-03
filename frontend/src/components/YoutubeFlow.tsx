import { useId, useMemo, useState, type FormEvent, type KeyboardEvent } from 'react'
import { api } from '../services/api'
import type { YoutubeVideo } from '../types/api'
import { formatDuration } from '../utils/format'
import { YOUTUBE_PROBLEMS } from '../utils/lyrics'
import { Trie } from '../utils/trie'
import { loadHistory, rememberVideo, type Searched } from '../utils/youtubeHistory'
import { LyricsTranslator } from './LyricsTranslator'
import { ErrorNote, Loading } from './ui'

/** Words to suggest: the title, the channel and the link of every video looked up before. */
function buildTrie(history: Searched[]): { trie: Trie; byText: Map<string, Searched> } {
  const trie = new Trie()
  const byText = new Map<string, Searched>()
  for (const item of history) {
    for (const text of [item.title, item.channel, item.url]) {
      if (!text) continue
      trie.insert(text)
      if (!byText.has(text)) byText.set(text, item)
    }
  }
  return { trie, byText }
}

export function YoutubeFlow() {
  const [history, setHistory] = useState(loadHistory)
  const { trie, byText } = useMemo(() => buildTrie(history), [history])
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const [video, setVideo] = useState<YoutubeVideo | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const listId = useId()

  const suggestions = open && text.trim() ? trie.suggest(text, 6) : []

  const lookUp = async (link: string) => {
    setOpen(false)
    setProblem(null)
    setBusy(true)
    try {
      const found = await api.youtube(link)
      setVideo(found)
      setHistory(rememberVideo({ url: found.url, title: found.title, channel: found.channel }))
    } catch (failure) {
      setVideo(null)
      const error = failure as Error & { code?: string }
      setProblem((error.code && YOUTUBE_PROBLEMS[error.code]) || error.message)
    } finally {
      setBusy(false)
    }
  }

  const choose = (suggestion: string) => {
    // A suggested title or channel stands for the link of that video.
    const link = byText.get(suggestion)?.url ?? suggestion
    setText(link)
    void lookUp(link)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (text.trim()) void lookUp(text.trim())
  }

  const keys = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' && suggestions.length) {
      event.preventDefault()
      setActive((active + 1) % suggestions.length)
    } else if (event.key === 'ArrowUp' && suggestions.length) {
      event.preventDefault()
      setActive((active - 1 + suggestions.length) % suggestions.length)
    } else if (event.key === 'Enter' && active >= 0 && suggestions[active]) {
      event.preventDefault()
      choose(suggestions[active])
    } else if (event.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div className="relative min-w-60 flex-1">
          <label htmlFor={`${listId}-input`}>YouTube link</label>
          <input
            id={`${listId}-input`}
            className="field mt-1"
            type="text"
            inputMode="url"
            autoComplete="off"
            maxLength={300}
            placeholder="https://www.youtube.com/watch?v=…"
            role="combobox"
            aria-expanded={suggestions.length > 0}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
            value={text}
            onChange={(event) => {
              setText(event.target.value)
              setOpen(true)
              setActive(-1)
            }}
            onKeyDown={keys}
            onBlur={() => setOpen(false)}
          />
          <ul
            id={listId}
            role="listbox"
            hidden={!suggestions.length}
            className="absolute z-10 mt-1 w-full overflow-hidden rounded-2xl border border-line bg-panel shadow-lg"
          >
            {suggestions.map((suggestion, i) => (
              <li
                key={suggestion}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={i === active}
                className={`cursor-pointer truncate px-4 py-2 ${i === active ? 'bg-well text-cyan' : ''}`}
                // mousedown fires before the input loses focus and closes the list
                onMouseDown={(event) => {
                  event.preventDefault()
                  choose(suggestion)
                }}
              >
                {suggestion}
              </li>
            ))}
          </ul>
        </div>
        <button type="submit" className="btn btn-primary" disabled={!text.trim() || busy}>
          {busy ? 'Reading…' : 'Extract details'}
        </button>
      </form>
      <p className="text-xs text-muted">
        MixCheck reads the video's title, channel and length. It does not download audio from
        YouTube: to measure the sound, upload your own file. Suggestions come from links you looked
        up before.
      </p>
      {problem && <ErrorNote message={problem} />}
      {busy && <Loading label="Reading the video…" />}

      {video && (
        <section className="card flex flex-col gap-4" aria-label="Video">
          <div className="flex flex-wrap gap-4">
            {video.thumbnail && (
              <img
                src={video.thumbnail}
                alt=""
                width={192}
                height={108}
                className="rounded-xl object-cover"
              />
            )}
            <div className="min-w-0 flex-1">
              <h2 className="font-display text-xl break-words">{video.title}</h2>
              <p className="text-muted">
                {video.channel}
                {video.duration_seconds != null && ` · ${formatDuration(video.duration_seconds)}`}
                {video.live && ' · live'}
              </p>
              <a className="link text-sm" href={video.url} target="_blank" rel="noreferrer">
                Open on YouTube
              </a>
            </div>
          </div>
          <LyricsTranslator />
        </section>
      )}
    </div>
  )
}

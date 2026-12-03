import { useSearchParams } from 'react-router-dom'
import { LyricsFlow } from '../components/LyricsFlow'
import { YoutubeFlow } from '../components/YoutubeFlow'
import { PageHeader } from '../components/ui'
import { UploadFlow } from './UploadPage'

const SOURCES = [
  ['file', 'Upload a beat'],
  ['lyrics', 'Lyrics'],
  ['youtube', 'YouTube link'],
] as const

/** One place to start: audio you upload, lyrics you bring, or a YouTube link. */
export function AnalyzePage() {
  const [params, setParams] = useSearchParams()
  const requested = params.get('source')
  const source = SOURCES.find(([id]) => id === requested)?.[0] ?? 'file'
  return (
    <>
      <PageHeader
        title="Analyze"
        subtitle="Measure a beat, explain and translate lyrics, or read a YouTube video's details."
      />
      <div role="tablist" aria-label="Source" className="flex flex-wrap gap-2">
        {SOURCES.map(([id, label]) => (
          <button
            key={id}
            role="tab"
            type="button"
            aria-selected={source === id}
            className={`btn ${source === id ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setParams(id === 'file' ? {} : { source: id }, { replace: true })}
          >
            {label}
          </button>
        ))}
      </div>
      {source === 'file' && <UploadFlow />}
      {source === 'lyrics' && <LyricsFlow />}
      {source === 'youtube' && <YoutubeFlow />}
    </>
  )
}

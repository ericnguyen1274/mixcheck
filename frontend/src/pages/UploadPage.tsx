import { useState, type DragEvent, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Icon } from '../components/Icon'
import { ErrorNote } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatBytes } from '../utils/format'
import { LANGUAGES, saveLanguage, savedLanguage } from '../utils/languages'

interface Upload {
  id: number
  name: string
  size: number
  progress: number
  trackId?: string
  error?: string
  note?: string
}

const EXTENSIONS = /\.(mp3|wav|flac)$/i
let nextId = 1

export function UploadFlow() {
  const stats = useAsync('stats', api.stats)
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [language, setLanguage] = useState(() => savedLanguage(''))
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const [uploads, setUploads] = useState<Upload[]>([])
  const limits = stats.data?.limits

  const choose = (chosen: File | undefined) => {
    if (!chosen) return
    setFile(null)
    if (!EXTENSIONS.test(chosen.name)) setProblem('Choose an MP3, WAV or FLAC file.')
    else if (limits && chosen.size > limits.max_upload_bytes)
      setProblem(`The file is larger than ${formatBytes(limits.max_upload_bytes)}.`)
    else {
      setProblem(null)
      setFile(chosen)
    }
  }

  const drop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    if (!busy) choose(event.dataTransfer.files[0])
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!file) return
    const id = nextId++
    const update = (change: Partial<Upload>) =>
      setUploads((all) => all.map((item) => (item.id === id ? { ...item, ...change } : item)))
    setUploads((all) => [{ id, name: file.name, size: file.size, progress: 0 }, ...all])
    setBusy(true)
    try {
      const track = await api.upload(file, title, (progress) => update({ progress }))
      update({ progress: 1, trackId: track.id })
      setFile(null)
      setTitle('')
      try {
        await api.analyze(track.id)
        if (language) await api.startLyrics(track.id, { target_language: language })
        update({ note: language ? 'Analysis and lyrics queued.' : 'Analysis queued.' })
      } catch (failure) {
        update({ note: `Processing not started: ${(failure as Error).message}` })
      }
    } catch (failure) {
      update({ error: (failure as Error).message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <div
          onDragOver={(event) => {
            event.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={drop}
          className={`flex flex-col items-center gap-4 rounded-3xl border-2 border-dashed px-4 py-12 text-center ${
            dragging
              ? 'border-cyan bg-[#16305a]'
              : 'border-[#6b63c9] bg-radial from-[#25205e] to-panel'
          }`}
        >
          <span className="flex size-20 items-center justify-center rounded-full border-2 border-violet bg-[#1b1850] shadow-[0_0_30px_rgba(139,124,255,0.6)]">
            <Icon name="upload" size={36} />
          </span>
          <p className="font-display text-xl break-all">
            {file ? file.name : 'Drop an audio file here'}
          </p>
          <label className="btn btn-ghost focus-within:outline-2 focus-within:outline-cyan">
            {file ? 'Choose another file' : 'Choose file'}
            <input
              type="file"
              accept=".mp3,.wav,.flac"
              className="sr-only"
              disabled={busy}
              onChange={(event) => {
                choose(event.target.files?.[0])
                event.target.value = ''
              }}
            />
          </label>
          <p className="text-muted">
            MP3, WAV or FLAC, mono or stereo
            {limits &&
              `, up to ${formatBytes(limits.max_upload_bytes)} and ${Math.round(limits.max_duration_seconds / 60)} minutes`}
          </p>
        </div>
        {problem && <ErrorNote message={problem} />}
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-60 flex-1">
            Title (optional)
            <input
              className="field mt-1"
              maxLength={200}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
          <label>
            Lyrics from vocals
            <select
              className="field mt-1"
              value={language}
              onChange={(event) => {
                setLanguage(event.target.value)
                saveLanguage(event.target.value)
              }}
            >
              <option value="">Off</option>
              {LANGUAGES.map(([code, name]) => (
                <option key={code} value={code}>
                  Translate into {name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="btn btn-primary" disabled={!file || busy}>
            {busy ? 'Uploading…' : 'Upload and analyze'}
          </button>
        </div>
      </form>
      {uploads.length > 0 && (
        <section className="card flex flex-col gap-3" aria-live="polite">
          <h2 className="text-lg font-semibold">This session</h2>
          {uploads.map((item) => (
            <div key={item.id} className="rounded-2xl border border-line bg-well p-4">
              <div className="flex flex-wrap justify-between gap-2">
                <span className="break-all">
                  {item.name} · {formatBytes(item.size)}
                </span>
                {item.error ? (
                  <span className="text-bad">{item.error}</span>
                ) : item.trackId ? (
                  <span className="text-ok">
                    Uploaded. {item.note}{' '}
                    <Link to={`/analyze/${item.trackId}`} className="link underline">
                      View track
                    </Link>
                  </span>
                ) : (
                  <span className="text-cyan">
                    {item.progress < 1
                      ? `Uploading ${Math.round(item.progress * 100)}%`
                      : 'Checking the audio…'}
                  </span>
                )}
              </div>
              {!item.error && !item.trackId && (
                <progress
                  className="mt-3 h-2 w-full accent-[#4fd8e8]"
                  max={1}
                  value={item.progress}
                  aria-label={`Upload progress for ${item.name}`}
                />
              )}
            </div>
          ))}
        </section>
      )}
    </>
  )
}

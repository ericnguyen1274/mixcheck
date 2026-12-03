import { useEffect, useRef, useState } from 'react'
import WaveSurfer from 'wavesurfer.js'
import { api } from '../services/api'
import { formatDuration } from '../utils/format'

function gradient(colors: string[]): CanvasGradient | string {
  const context = document.createElement('canvas').getContext('2d')
  if (!context) return colors[0]
  const fill = context.createLinearGradient(0, 0, Math.max(600, window.innerWidth), 0)
  colors.forEach((color, i) => fill.addColorStop(i / (colors.length - 1), color))
  return fill
}

/** Audio playback with a seekable waveform drawn from the backend's precomputed peaks. */
export function Player(props: { trackId: string; peaks: number[] | null; duration: number }) {
  const { trackId, peaks, duration } = props
  const container = useRef<HTMLDivElement>(null)
  const wave = useRef<WaveSurfer | null>(null)
  const resumeAt = useRef(0)
  const retried = useRef(false)
  const [reloads, setReloads] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [ready, setReady] = useState(false)
  const [time, setTime] = useState(0)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    let instance: WaveSurfer | null = null
    api.playbackUrl(trackId).then(
      ({ url }) => {
        if (cancelled || !container.current) return
        instance = WaveSurfer.create({
          container: container.current,
          url,
          // Without peaks (not analyzed yet) the line is flat, but playback and seeking work.
          peaks: [peaks ?? [0.02, 0.02]],
          duration,
          height: 150,
          barWidth: 3,
          barGap: 2,
          barRadius: 3,
          barMinHeight: 2,
          cursorColor: '#ffffff',
          cursorWidth: 2,
          waveColor: gradient(['#4a3aa0', '#2c4f9e', '#7a3a78']),
          progressColor: gradient(['#8b7cff', '#4fd8e8', '#ff8cc6']),
          dragToSeek: true,
        })
        wave.current = instance
        instance.on('ready', () => {
          setReady(true)
          if (resumeAt.current) instance?.setTime(resumeAt.current)
        })
        instance.on('play', () => setPlaying(true))
        instance.on('pause', () => setPlaying(false))
        instance.on('finish', () => setPlaying(false))
        instance.on('timeupdate', (seconds) => {
          setTime(seconds)
          if (seconds > 0) {
            resumeAt.current = seconds
            retried.current = false
          }
        })
        instance.on('error', () => {
          // The signed URL expires; request a new one once before giving up.
          if (!retried.current) {
            retried.current = true
            setReloads((count) => count + 1)
          } else setError('The audio could not be played in this browser.')
        })
      },
      (failure: Error) => !cancelled && setError(failure.message),
    )
    return () => {
      cancelled = true
      instance?.destroy()
      wave.current = null
      setReady(false)
      setPlaying(false)
    }
  }, [trackId, peaks, duration, reloads])

  return (
    <div className="rounded-2xl border border-line bg-well p-4">
      <div
        ref={container}
        role="group"
        aria-label="Waveform. Click or drag to seek."
        className="min-h-[150px]"
      />
      <div className="mt-4 flex flex-wrap items-center gap-4">
        <button
          type="button"
          aria-label={playing ? 'Pause' : 'Play'}
          disabled={!ready}
          onClick={() => wave.current?.playPause().catch(() => setError('Playback failed.'))}
          className="flex size-16 cursor-pointer items-center justify-center rounded-full border-2 border-violet bg-radial from-[#5b3fd6] to-[#1b1850] shadow-[0_0_30px_rgba(139,124,255,0.6)] disabled:opacity-50"
        >
          <svg aria-hidden="true" width="28" height="28" viewBox="0 0 24 24" fill="white">
            <path d={playing ? 'M6 5h4v14H6zM14 5h4v14h-4z' : 'M8 5v14l11-7z'} />
          </svg>
        </button>
        <label className="flex flex-1 items-center gap-3">
          <span className="tabular-nums">{formatDuration(time)}</span>
          <input
            type="range"
            aria-label="Seek"
            className="min-w-24 flex-1 accent-[#8b7cff]"
            min={0}
            max={duration}
            step={0.1}
            value={time}
            disabled={!ready}
            onChange={(event) => wave.current?.setTime(Number(event.target.value))}
          />
          <span className="text-muted tabular-nums">{formatDuration(duration)}</span>
        </label>
      </div>
      {error && (
        <p role="alert" className="mt-3 text-bad">
          {error}
        </p>
      )}
    </div>
  )
}

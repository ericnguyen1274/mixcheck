import { useEffect, useRef } from 'react'
import type { Visualization } from '../types/api'
import { formatDuration, formatNumber } from '../utils/format'
import { colorFor, FLOOR_DB } from '../utils/spectrogram'

export function Spectrogram({ data }: { data: Visualization }) {
  const canvas = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const element = canvas.current
    const context = element?.getContext('2d')
    if (!element || !context) return
    const columns = data.spectrogram_db.length
    const rows = data.frequencies_hz.length
    element.width = columns
    element.height = rows
    const image = context.createImageData(columns, rows)
    data.spectrogram_db.forEach((column, x) => {
      column.forEach((level, bin) => {
        // Low frequencies belong at the bottom.
        const offset = ((rows - 1 - bin) * columns + x) * 4
        image.data.set([...colorFor(level), 255], offset)
      })
    })
    context.putImageData(image, 0, 0)
  }, [data])

  const frequencies = data.frequencies_hz
  const label = (hz: number) =>
    hz >= 1000 ? `${formatNumber(hz / 1000)} kHz` : `${formatNumber(hz, 0)} Hz`
  const ticks = [1, 0.75, 0.5, 0.25, 0].map(
    (position) => frequencies[Math.round(position * (frequencies.length - 1))],
  )
  return (
    <figure>
      <div className="flex gap-3">
        <div
          aria-hidden="true"
          className="flex h-64 flex-col justify-between text-right text-xs text-muted"
        >
          {ticks.map((hz) => (
            <span key={hz}>{label(hz)}</span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <canvas
            ref={canvas}
            role="img"
            aria-label="Spectrogram: time left to right, frequency low to high, brighter is louder"
            className="h-64 w-full rounded-xl"
          />
          <div aria-hidden="true" className="mt-2 flex justify-between text-xs text-muted">
            <span>0:00</span>
            <span>{formatDuration(data.duration_seconds / 2)}</span>
            <span>{formatDuration(data.duration_seconds)}</span>
          </div>
        </div>
      </div>
      <figcaption className="mt-2 text-xs text-muted">
        Logarithmic frequency scale. Colour runs from {formatNumber(FLOOR_DB, 0)} dB (dark) to 0 dB
        (bright), relative to a full-scale sine.
      </figcaption>
    </figure>
  )
}

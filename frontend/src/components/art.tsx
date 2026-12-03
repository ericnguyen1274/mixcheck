// Decorative artwork. The colours come from the track id and carry no information.
function hueOf(id: string): number {
  let hash = 0
  for (const char of id) hash = (hash * 31 + char.charCodeAt(0)) % 360
  // Keep within blue, violet, pink and orange so the art suits the theme.
  return 185 + (hash % 180)
}

export function CoverArt({ id, className = 'size-9' }: { id: string; className?: string }) {
  const hue = hueOf(id)
  return (
    <span
      aria-hidden="true"
      className={`block shrink-0 rounded-xl ${className}`}
      style={{
        background: `radial-gradient(circle at 50% 42%, hsl(${(hue + 60) % 360} 95% 75%) 0 14%, hsl(${(hue + 30) % 360} 85% 65%) 15% 28%, hsl(${hue} 75% 55%) 52%, #151642 80%)`,
      }}
    />
  )
}

/** A static picture of the measured waveform peaks. */
export function MiniWaveform({ peaks, color }: { peaks: number[]; color?: string }) {
  const bars = Math.min(140, peaks.length)
  const heights = Array.from({ length: bars }, (_, i) => {
    const from = Math.floor((i * peaks.length) / bars)
    const to = Math.floor(((i + 1) * peaks.length) / bars)
    return Math.max(...peaks.slice(from, to))
  })
  return (
    <svg
      aria-hidden="true"
      className="h-24 w-full"
      viewBox={`0 0 ${bars * 5} 100`}
      preserveAspectRatio="none"
    >
      {heights.map((value, i) => {
        const height = Math.max(3, Math.min(1, value) * 100)
        return (
          <rect
            key={i}
            x={i * 5}
            y={(100 - height) / 2}
            width="3"
            height={height}
            rx="1.5"
            fill={color ?? `hsl(${250 + (i / bars) * 80} 85% 68%)`}
          />
        )
      })}
    </svg>
  )
}

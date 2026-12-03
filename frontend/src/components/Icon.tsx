const PATHS = {
  logo: 'M3 10v4M7.5 6v12M12 3v18M16.5 7v10M21 10v4',
  dashboard: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
  upload: 'M12 16V4M7 9l5-5 5 5M4 17v3h16v-3',
  compare: 'M7 4v16M3 16l4 4 4-4M17 20V4M13 8l4-4 4 4',
  history: 'M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2',
  settings: 'M4 6h10M18 6h2M4 12h2M10 12h10M4 18h12M16 4v4M8 10v4M18 16v4',
  note: 'M9 18V5l11-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0M20 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  pulse: 'M3 12h4l3-8 4 16 3-8h4',
  volume: 'M4 9v6h4l5 4V5L8 9zM17 8a6 6 0 0 1 0 8',
  peak: 'M3 20l7-14 4 8 2-4 5 10',
  target: 'M12 3v18M3 12h18M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8',
  width: 'M3 12h18M7 8l-4 4 4 4M17 8l4 4-4 4',
  wave: 'M3 12c3-10 6-10 9 0s6 10 9 0',
  disk: 'M4 5h16v6H4zM4 13h16v6H4zM8 8h.01M8 16h.01',
} as const

export type IconName = keyof typeof PATHS

export function Icon({ name, size = 22 }: { name: IconName; size?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={PATHS[name]} />
    </svg>
  )
}

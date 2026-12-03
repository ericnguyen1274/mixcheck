import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Visualization } from '../types/api'
import { formatNumber } from '../utils/format'

const AXIS = { stroke: '#a6abcf', fontSize: 12, tickLine: false }
const TOOLTIP = {
  contentStyle: { background: '#0c0d26', border: '1px solid #4b4f8c', borderRadius: 12 },
  itemStyle: { color: '#f1f2ff' },
  labelStyle: { color: '#a6abcf' },
  cursor: { fill: 'rgba(255,255,255,0.06)' },
}
export const A_COLOR = '#8b7cff'
export const B_COLOR = '#4fd8e8'

const hertz = (hz: number) => (hz >= 1000 ? `${+(hz / 1000).toFixed(1)}k` : `${Math.round(hz)}`)
const decibels = (value: unknown) => `${formatNumber(Number(value))} dB`

export function SpectrumChart({ data }: { data: Visualization }) {
  const points = data.frequencies_hz.map((hz, i) => ({ hz, level: data.spectrum_db[i] }))
  return (
    <ResponsiveContainer width="100%" height={240}>
      <AreaChart data={points} margin={{ left: -10, right: 8, top: 8 }}>
        <defs>
          <linearGradient id="spectrum-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={B_COLOR} stopOpacity={0.7} />
            <stop offset="100%" stopColor="#4f46e5" stopOpacity={0.05} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#23264a" vertical={false} />
        <XAxis dataKey="hz" tickFormatter={hertz} minTickGap={32} {...AXIS} />
        <YAxis domain={[-90, 0]} ticks={[-90, -60, -30, 0]} unit="" {...AXIS} />
        <Tooltip
          {...TOOLTIP}
          labelFormatter={(hz) => `${hertz(Number(hz))} Hz`}
          formatter={decibels}
        />
        <Area
          name="Average level"
          dataKey="level"
          stroke={B_COLOR}
          fill="url(#spectrum-fill)"
          baseValue={-90}
          isAnimationActive={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function SpectrumOverlay({ a, b }: { a: Visualization; b: Visualization }) {
  const points = a.frequencies_hz.map((hz, i) => ({ hz, a: a.spectrum_db[i], b: b.spectrum_db[i] }))
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={points} margin={{ left: -10, right: 8, top: 8 }}>
        <CartesianGrid stroke="#23264a" vertical={false} />
        <XAxis dataKey="hz" tickFormatter={hertz} minTickGap={32} {...AXIS} />
        <YAxis domain={[-90, 0]} ticks={[-90, -60, -30, 0]} {...AXIS} />
        <Tooltip
          {...TOOLTIP}
          labelFormatter={(hz) => `${hertz(Number(hz))} Hz`}
          formatter={decibels}
        />
        <Legend />
        <Line
          name="Track A"
          dataKey="a"
          stroke={A_COLOR}
          dot={false}
          strokeWidth={2}
          isAnimationActive={false}
        />
        <Line
          name="Track B (dashed)"
          dataKey="b"
          stroke={B_COLOR}
          dot={false}
          strokeWidth={2}
          strokeDasharray="6 4"
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  )
}

export function BandsComparison({ rows }: { rows: { name: string; a: number; b: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={rows} margin={{ left: -10, right: 8, top: 20 }}>
        <CartesianGrid stroke="#23264a" vertical={false} />
        <XAxis dataKey="name" {...AXIS} />
        <YAxis unit="%" domain={[0, 100]} {...AXIS} />
        <Tooltip {...TOOLTIP} formatter={(value) => `${formatNumber(Number(value))}%`} />
        <Legend />
        <defs>
          <pattern
            id="stripes"
            width="8"
            height="8"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <rect width="8" height="8" fill="#17627a" />
            <rect width="4" height="8" fill={B_COLOR} />
          </pattern>
        </defs>
        <Bar
          name="Track A"
          dataKey="a"
          fill={A_COLOR}
          radius={[6, 6, 0, 0]}
          isAnimationActive={false}
        />
        <Bar
          name="Track B (striped)"
          dataKey="b"
          fill="url(#stripes)"
          radius={[6, 6, 0, 0]}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  )
}

/** One measurement, A beside B. */
export function PairChart(props: { title: string; a: number; b: number; digits: number }) {
  const rows = [
    { name: 'A', value: props.a },
    { name: 'B', value: props.b },
  ]
  return (
    <figure className="rounded-2xl border border-line bg-well p-3">
      <figcaption className="text-sm text-muted">{props.title}</figcaption>
      <ResponsiveContainer width="100%" height={160}>
        <BarChart data={rows} margin={{ top: 22, right: 4, left: 4 }}>
          <XAxis dataKey="name" {...AXIS} />
          <YAxis hide domain={[0, 'dataMax']} />
          <Bar dataKey="value" radius={[6, 6, 0, 0]} isAnimationActive={false}>
            <Cell fill={A_COLOR} />
            <Cell fill={B_COLOR} />
            <LabelList
              dataKey="value"
              position="top"
              fill="#f1f2ff"
              fontSize={12}
              formatter={(value) => formatNumber(Number(value), props.digits)}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </figure>
  )
}

/** Level differences share a unit (dB), so they can share one axis. */
export function LevelDifferences({ rows }: { rows: { name: string; value: number }[] }) {
  const largest = Math.max(1, ...rows.map((row) => Math.abs(row.value)))
  const bound = Math.ceil(largest * 1.2)
  return (
    <ResponsiveContainer width="100%" height={60 + rows.length * 44}>
      <BarChart data={rows} layout="vertical" margin={{ left: 20, right: 20 }}>
        <CartesianGrid stroke="#23264a" horizontal={false} />
        <XAxis type="number" domain={[-bound, bound]} {...AXIS} />
        <YAxis type="category" dataKey="name" width={130} {...AXIS} />
        <ReferenceLine x={0} stroke="#a6abcf" />
        <Tooltip {...TOOLTIP} formatter={decibels} />
        <Bar name="B − A" dataKey="value" isAnimationActive={false}>
          {rows.map((row) => (
            <Cell key={row.name} fill={row.value >= 0 ? B_COLOR : A_COLOR} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart,
  ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { count, pct, riskColors, riskNames, risks } from '../services/format'
import type { Contribution, Point, RiskDistribution } from '../services/types'
import { Empty } from './UI'

const tick = { fontSize: 12, fill: '#5d6c82' }
const grid = '#e9eef5'
const blue = '#3769b7'

export function Distribution({ distribution }: { distribution: RiskDistribution }) {
  const rows = risks.map(risk => ({ name: riskNames[risk], value: distribution[risk] || 0, color: riskColors[risk] }))
  const total = rows.reduce((sum, row) => sum + row.value, 0)
  return <div className="risk-body">
    <div className="donut">
      {total > 0 && <ResponsiveContainer width="100%" height="100%">
        <PieChart><Pie data={rows} dataKey="value" nameKey="name" innerRadius="76%" outerRadius="94%"
          paddingAngle={2} stroke="none" isAnimationActive={false}>
          {rows.map(row => <Cell key={row.name} fill={row.color} />)}
        </Pie><Tooltip /></PieChart>
      </ResponsiveContainer>}
      <div className={'donut-center ' + (total ? '' : 'donut-empty')}><strong>{count(total)}</strong><span>Assessments</span></div>
    </div>
    <div className="risk-legend">{rows.map(row => <div key={row.name}>
      <i style={{ background: row.color }} /><span>{row.name}</span><strong>{count(row.value)}</strong>
      <small>{total ? pct(row.value / total, 0) : '—'}</small>
    </div>)}</div>
  </div>
}

export function Trend({ points }: { points: { date: string; count: number }[] }) {
  return <div className="chart" aria-label="Daily assessment counts in UTC">
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={points} margin={{ top: 12, right: 10, bottom: 0, left: -21 }}>
        <CartesianGrid stroke={grid} vertical={false} />
        <XAxis dataKey="date" tick={tick} axisLine={false} tickLine={false} minTickGap={18} />
        <YAxis allowDecimals={false} tick={tick} axisLine={false} tickLine={false}
          domain={[0, (maximum: number) => Math.max(maximum, 4)]} />
        <Tooltip cursor={{ fill: '#f0f4fb' }} />
        <Bar dataKey="count" name="Assessments" fill={blue} radius={[4, 4, 0, 0]} maxBarSize={28} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  </div>
}

export function Curve({ points, xLabel, yLabel, reference = false }: {
  points: Point[]; xLabel: string; yLabel: string; reference?: boolean
}) {
  return <div className="chart">
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={points} margin={{ top: 10, right: 14, bottom: 21, left: 12 }}>
        <CartesianGrid stroke={grid} />
        <XAxis type="number" dataKey="x" domain={[0, 1]} tick={tick} tickFormatter={value => pct(value, 0)}
          label={{ value: xLabel, position: 'bottom', fill: '#56657b', fontSize: 12 }} />
        <YAxis type="number" domain={[0, 1]} tick={tick} tickFormatter={value => pct(value, 0)}
          label={{ value: yLabel, angle: -90, position: 'insideLeft', fill: '#56657b', fontSize: 12 }} />
        {reference && <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#9ba9bd" strokeDasharray="4 4" />}
        <Tooltip labelFormatter={value => pct(Number(value))} formatter={value => pct(Number(value))} />
        <Line dataKey="y" name={yLabel} stroke={blue} strokeWidth={2.5} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  </div>
}

export function ContributionChart({ contributions }: { contributions: Contribution[] }) {
  const rows = contributions.filter(row => Math.abs(row.contribution) > 1e-8).slice(0, 9)
  if (!rows.length) return <Empty title="No measurable feature contributions" />
  const max = Math.max(...rows.map(row => Math.abs(row.contribution)))
  return <div className="contributions">{rows.map(row => {
    const increase = row.contribution > 0
    return <div className="contribution" key={row.feature}>
      <span>{row.label}</span>
      <div className="contribution-track">
        <i className={increase ? 'increase' : 'decrease'}
          style={{ width: (Math.abs(row.contribution) / max * 50) + '%' }} />
      </div>
      <strong className={increase ? 'positive' : 'negative'}>{increase ? '+' : '−'}{(Math.abs(row.contribution) * 100).toFixed(2)} pp</strong>
    </div>
  })}</div>
}

export function Bars({ rows, nameKey, valueKey, label }: {
  rows: object[]; nameKey: string; valueKey: string; label: string
}) {
  return <div className="chart"><ResponsiveContainer width="100%" height="100%">
    <BarChart data={rows} margin={{ top: 12, right: 10, bottom: 4, left: -18 }}>
      <CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey={nameKey} tick={tick} minTickGap={13} />
      <YAxis allowDecimals={false} tick={tick} /><Tooltip /><Legend />
      <Bar dataKey={valueKey} name={label} fill={blue} radius={[4, 4, 0, 0]} isAnimationActive={false} />
    </BarChart>
  </ResponsiveContainer></div>
}

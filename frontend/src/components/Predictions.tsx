import { Link } from 'react-router-dom'
import { dateTime, pct, riskNames } from '../services/format'
import type { Detail, Prediction } from '../services/types'
import { ContributionChart } from './Charts'
import { Empty, Panel, RiskBadge } from './UI'

export function PredictionTable({ rows }: { rows: Prediction[] }) {
  if (!rows.length) return <Empty title="No assessments to display" description="Submitted assessments will appear here." />
  return <div className="table-scroll"><table>
    <thead><tr><th>Assessment ID</th><th>Submitted</th><th>Default probability</th><th>Risk category</th><th>Source</th></tr></thead>
    <tbody>{rows.map(row => <tr key={row.id}>
      <td><Link to={'/history/' + row.id} className="table-link" title={row.id}>{row.id.slice(0, 12)}</Link></td>
      <td>{dateTime(row.created_at)}</td><td className="number">{pct(row.probability)}</td>
      <td><RiskBadge risk={row.risk} /></td><td className="capitalize">{row.source}</td>
    </tr>)}</tbody>
  </table></div>
}

export function PredictionResult({ result }: { result: Detail }) {
  const signs = [
    { label: 'Increasing estimated risk', rows: result.explanation.contributions.filter(row => row.contribution > 1e-8) },
    { label: 'Reducing estimated risk', rows: result.explanation.contributions.filter(row => row.contribution < -1e-8) },
  ]
  return <div className="stack">
    <Panel title="Assessment result" action={<RiskBadge risk={result.risk} />}>
      <div className="result-top"><div><span className="muted">Estimated default probability</span>
        <strong>{pct(result.probability)}</strong></div>
        <div><span className="muted">Illustrative recommendation</span><b>{result.recommendation}</b>
          <span className="muted">{riskNames[result.risk]} risk category · human review required</span></div>
      </div>
      <p className="body-copy">{result.explanation.summary}</p>
      <dl className="meta"><div><dt>Model release</dt><dd>{result.model_version}</dd></div>
        <div><dt>Submitted</dt><dd>{dateTime(result.created_at)}</dd></div>
        <div><dt>Assessment ID</dt><dd>{result.id}</dd></div>
        <div><dt>Request ID</dt><dd>{result.request_id}</dd></div></dl>
    </Panel>
    <Panel title="What influenced this estimate?"
      detail={'SHAP contributions relative to a ' + pct(result.explanation.baseline) + ' reference probability.'}>
      <ContributionChart contributions={result.explanation.contributions} />
      <div className="two-col factor-list">{signs.map(item => <div key={item.label}>
        <h3>{item.label}</h3><p>{item.rows.slice(0, 3).map(row => row.label).join(', ') || 'None observed'}</p>
      </div>)}</div>
      <p className="fine-print">Contributions are model associations. The reference reflects a sampled training background.</p>
    </Panel>
  </div>
}

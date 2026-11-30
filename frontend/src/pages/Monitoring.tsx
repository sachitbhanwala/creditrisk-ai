import { Activity, CircleAlert, Clock3, Database } from 'lucide-react'
import { Bars, Distribution } from '../components/Charts'
import { Empty, ErrorState, Loading, PageTitle, Panel, Stat } from '../components/UI'
import { useApi } from '../services/api'
import { count, dateTime, decimal, modelNames, pct } from '../services/format'
import type { Drift, Health } from '../services/types'

export function Monitoring() {
  const health = useApi<Health>('/monitoring/health')
  const drift = useApi<Drift>('/monitoring/drift')
  return <>
    <PageTitle title="Monitoring & data quality" description="Review inference traffic, data quality and changes in feature distributions." />
    <div className="stack">
      {health.loading && <Loading />}
      {health.error && <ErrorState message={health.error} />}
      {health.data && <HealthData data={health.data} />}
      <Panel title="Feature drift" detail="Population Stability Index compares recent active-model inputs with its training reference.">
        {drift.loading && <Loading />}
        {drift.error && <ErrorState message={drift.error} />}
        {drift.data?.status === 'insufficient_data' && <Empty title="Insufficient inference data"
          description={count(drift.data.count) + ' observations available out of ' + count(drift.data.minimum) + ' required in the ' +
            drift.data.window_days + '-day window.'} />}
        {drift.data?.status === 'available' && <>
          <div className="table-scroll"><table><thead><tr><th>Feature</th><th>PSI</th><th>Status</th></tr></thead>
            <tbody>{drift.data.features.map(row => <tr key={row.feature}><td>{row.label}</td>
              <td className="number">{decimal(row.psi)}</td><td><span className={'badge ' +
                ({ stable: 'low', warning: 'moderate', critical: 'very_high' })[row.status]}>{row.status}</span></td></tr>)}</tbody>
          </table></div>
          <p className="fine-print panel-footer">{count(drift.data.count)} observations · Warning ≥ {drift.data.warning_threshold} · Critical ≥ {drift.data.critical_threshold}</p>
        </>}
        <p className="fine-print panel-footer">PSI measures input distribution shifts. Monitoring predictive performance requires observed default outcomes.</p>
      </Panel>
    </div>
  </>
}

function HealthData({ data }: { data: Health }) {
  return <>
    <div className="stats-grid">
      <Stat label="Prediction volume" value={count(data.prediction_volume)} hint={'Last ' + data.window_days + ' days'} icon={Activity} />
      <Stat label="Validation failures" value={count(data.validation_failures)} hint="Rejected requests and CSV rows" icon={CircleAlert} tone="amber" />
      <Stat label="Median scoring latency" value={data.latency_p50_ms == null ? '—' : decimal(data.latency_p50_ms, 0) + ' ms'}
        hint={data.latency_p95_ms == null ? 'Waiting for assessments' : 'P95 · ' + decimal(data.latency_p95_ms, 0) + ' ms'}
        icon={Clock3} tone="indigo" />
      <Stat label="Monitoring sample" value={count(data.sample_size)} hint="Most recent recorded assessments" icon={Database} tone="green" />
    </div>
    <div className="two-col">
      <Panel title="Predicted probability distribution" detail="Recorded estimates grouped by ten-point intervals.">
        {data.probability_distribution.length
          ? <Bars rows={data.probability_distribution} nameKey="range" valueKey="count" label="Assessments" />
          : <Empty title="No estimates in this window" />}
      </Panel>
      <Panel title="Missing input rates" detail="Share of sampled assessments with an unreported value.">
        {Object.keys(data.missing_rates).length ? <div className="missing-list">{Object.entries(data.missing_rates).map(([field, value]) =>
          <div key={field}><span className="capitalize">{field.replaceAll('_', ' ')}</span><strong>{pct(value)}</strong></div>)}
        </div> : <Empty title="No sampled inputs" />}
      </Panel>
    </div>
    <Panel title="Risk category distribution" detail="All recorded assessments in the monitoring window.">
      <Distribution distribution={data.risk_distribution} />
    </Panel>
    <Panel title="Model deployment history" detail="Versions served by this workspace.">
      {data.versions.length ? <div className="table-scroll"><table><thead><tr>
        <th>Release</th><th>Model</th><th>MLflow version</th><th>Last promoted</th><th>Predictions in window</th>
      </tr></thead><tbody>{data.versions.map(row => <tr key={row.version}>
        <td className="mono">{row.version}</td><td>{modelNames[row.name]}</td><td>{row.registry_version}</td>
        <td>{dateTime(row.promoted_at)}</td><td>{count(data.model_usage[row.version] || 0)}</td>
      </tr>)}</tbody></table></div> : <Empty title="No model deployments" />}
    </Panel>
  </>
}

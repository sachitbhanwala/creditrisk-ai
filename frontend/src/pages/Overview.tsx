import { Activity, CalendarDays, ClipboardList, Cpu, Plus, ShieldCheck, TrendingUp } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Distribution, Trend } from '../components/Charts'
import { PredictionTable } from '../components/Predictions'
import { Empty, ErrorState, Loading, PageTitle, Panel, Stat } from '../components/UI'
import { useApi } from '../services/api'
import { count, decimal, modelNames, pct, shortDate } from '../services/format'
import type { Summary } from '../services/types'

export function Overview() {
  const query = useApi<Summary>('/analytics/overview')
  return <>
    <PageTitle title="Risk overview" description="Monitor credit assessments and the active default-risk model."
      actions={<Link className="button primary" to="/assess"><Plus size={17} /> New assessment</Link>} />
    {query.loading && <Loading />}
    {query.error && <ErrorState message={query.error} />}
    {query.data && <OverviewData data={query.data} />}
  </>
}

function OverviewData({ data }: { data: Summary }) {
  const range = data.trend.length ? shortDate(data.trend[0].date) + ' – ' + shortDate(data.trend.at(-1)!.date) : ''
  const elevated = (data.risk_distribution.high || 0) + (data.risk_distribution.very_high || 0)
  return <div className="stack">
    <div className="stats-grid">
      <Stat label="Total assessments" value={count(data.total)} hint="All recorded assessments" icon={ClipboardList} />
      <Stat label="Average default probability" value={pct(data.average_probability)} hint="Calibrated model estimates" icon={TrendingUp} tone="indigo" />
      <Stat label="Elevated risk" value={count(elevated)} hint="High and very high categories" icon={Activity} tone="amber" />
      <Stat label="Active model" value={data.model ? modelNames[data.model.name] : '—'}
        hint={data.model ? 'MLflow registry version ' + data.model.registry_version : 'Awaiting reviewed release'} icon={Cpu} tone="green" />
    </div>
    <div className="dashboard-grid">
      <Panel title="Assessment activity" detail="Daily assessments recorded by the API"
        action={<span className="pill"><CalendarDays size={14} /> {range}</span>}>
        <Trend points={data.trend.map(item => ({ ...item, date: shortDate(item.date) }))} />
      </Panel>
      <Panel title="Risk distribution" detail="All recorded assessments">
        <Distribution distribution={data.risk_distribution} />
      </Panel>
    </div>
    <div className="dashboard-grid bottom">
      <Panel title="Recent assessments" detail="Latest activity in this workspace"
        action={<Link to="/history" className="button quiet">View history</Link>}>
        <PredictionTable rows={data.recent} />
      </Panel>
      <Panel title="Model performance" detail="Held-out evaluation">
        {data.model ? <div className="model-summary">
          <div className="model-status"><ShieldCheck size={18} /><strong>{modelNames[data.model.name]}</strong><span className="badge low">Active</span></div>
          <dl>
            <div><dt>ROC-AUC</dt><dd>{decimal(data.model.roc_auc)}</dd></div>
            <div><dt>PR-AUC</dt><dd>{decimal(data.model.pr_auc)}</dd></div>
            <div><dt>Brier score</dt><dd>{decimal(data.model.brier)}</dd></div>
          </dl>
          <Link className="table-link" to="/performance">View evaluation</Link>
        </div> : <Empty title="No active model" description="Promote a reviewed model to view evaluation results." />}
      </Panel>
    </div>
  </div>
}

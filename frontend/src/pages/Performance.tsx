import { Activity, Crosshair, Gauge, Scale } from 'lucide-react'
import { Curve } from '../components/Charts'
import { ErrorState, Loading, PageTitle, Panel, Stat } from '../components/UI'
import { useApi } from '../services/api'
import { count, decimal, modelNames, pct, riskNames } from '../services/format'
import type { Importance, Performance as Report } from '../services/types'

export function Performance() {
  const performance = useApi<Report>('/analytics/model-performance')
  const importance = useApi<Importance>('/analytics/feature-importance')
  return <>
    <PageTitle title="Model performance" description="Compare validation results and inspect the selected model on held-out records." />
    {performance.loading && <Loading />}
    {performance.error && <ErrorState message={performance.error} />}
    {performance.data && <PerformanceData report={performance.data} />}
    <div className="section-space">
      <Panel title="Global feature importance" detail="Mean absolute SHAP contribution to default probability on the held-out sample.">
        {importance.loading && <Loading />}
        {importance.error && <ErrorState message={importance.error} />}
        {importance.data && <div className="importance-list">{importance.data.items.map(item => {
          const max = importance.data?.items[0]?.value || 1
          return <div key={item.feature}><span>{item.label}</span><div className="importance-track">
            <i style={{ width: (item.value / max * 100) + '%' }} /></div><strong>{(item.value * 100).toFixed(2)} pp</strong></div>
        })}</div>}
      </Panel>
    </div>
  </>
}

function PerformanceData({ report }: { report: Report }) {
  const { test } = report
  const metrics = [
    ['Accuracy', pct(test.accuracy)], ['Precision', pct(test.precision)], ['Recall', pct(test.recall)],
    ['F1 score', decimal(test.f1)], ['False positive rate', pct(test.fpr)], ['False negative rate', pct(test.fnr)],
  ]
  return <div className="stack">
    <div className="stats-grid">
      <Stat label="ROC-AUC" hint="Held-out discrimination" value={decimal(test.roc_auc)} icon={Activity} />
      <Stat label="PR-AUC" hint="Precision–recall area" value={decimal(test.pr_auc)} icon={Crosshair} tone="indigo" />
      <Stat label="KS statistic" hint="Maximum class separation" value={decimal(test.ks)} icon={Gauge} tone="amber" />
      <Stat label="Brier score" hint="Mean squared probability error" value={decimal(test.brier)} icon={Scale} tone="green" />
    </div>
    <Panel title="Validation comparison" detail="Each classifier uses its own validation cost-minimizing cutoff.">
      <div className="table-scroll"><table><thead><tr>
        {['Model', 'CV average precision', 'ROC-AUC', 'PR-AUC', 'Brier', 'Precision', 'Recall', 'F1', 'KS'].map(label => <th key={label}>{label}</th>)}
      </tr></thead><tbody>{report.comparison.map(row => <tr key={row.name}>
        <td><strong>{modelNames[row.name]}</strong> {row.selected && <span className="badge low">Selected</span>}</td>
        {[row.cv_average_precision, row.validation.roc_auc, row.validation.pr_auc, row.validation.brier,
          row.validation.precision, row.validation.recall, row.validation.f1, row.validation.ks].map((v, i) =>
          <td key={i} className="number">{decimal(v)}</td>)}
      </tr>)}</tbody></table></div>
      <p className="fine-print panel-footer">Validation average precision minus Brier score determined selection. ROC-AUC breaks ties.</p>
    </Panel>
    <div className="two-col">
      <Panel title="ROC curve" detail="Held-out true-positive rate across false-positive rates">
        <Curve points={test.curves.roc} xLabel="False positive rate" yLabel="True positive rate" reference />
      </Panel>
      <Panel title="Calibration curve" detail="Ten quantile bins on the held-out set">
        <Curve points={test.curves.calibration} xLabel="Estimated probability" yLabel="Observed frequency" reference />
      </Panel>
      <Panel title="Precision–recall curve" detail="Held-out ranking performance for the default class">
        <Curve points={test.curves.precision_recall} xLabel="Recall" yLabel="Precision" />
      </Panel>
      <Panel title="Confusion matrix" detail={'Held-out classification at a ' + pct(report.boundaries[1]) + ' default cutoff.'}>
        <div className="table-scroll"><table className="confusion"><thead><tr>
          <th>Observed outcome</th><th>Predicted non-default</th><th>Predicted default</th>
        </tr></thead><tbody>{test.confusion_matrix.map((row, i) => <tr key={i}>
          <th scope="row">{i ? 'Default' : 'Non-default'}</th>
          {row.map((value, j) => <td key={j} className={i === j ? 'matrix-agree' : 'matrix-disagree'}>{count(value)}</td>)}
        </tr>)}</tbody></table></div>
        <dl className="meta evaluation-meta">{metrics.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
      </Panel>
    </div>
    <div className="two-col">
      <Panel title="Error analysis" detail="Mistakes at the held-out binary cutoff.">
        <div className="table-scroll"><table><thead><tr><th>Error type</th><th>Count</th><th>Mean estimated PD</th><th>Mean latest status</th></tr></thead>
          <tbody>{test.errors.map(row => <tr key={row.type}><td className="capitalize">{row.type.replaceAll('_', ' ')}</td>
            <td>{count(row.count)}</td><td>{pct(row.mean_probability)}</td><td>{decimal(row.mean_latest_status, 2)}</td></tr>)}</tbody>
        </table></div>
      </Panel>
      <Panel title="Risk bands" detail="Compare mean predictions with observed default frequencies.">
        <div className="table-scroll"><table><thead><tr><th>Band</th><th>Count</th><th>Mean estimated PD</th><th>Observed default</th></tr></thead>
          <tbody>{test.risk_bands.map(row => <tr key={row.risk}><td>{riskNames[row.risk]}</td><td>{count(row.count)}</td>
            <td>{pct(row.mean_probability)}</td><td>{pct(row.observed_default_rate)}</td></tr>)}</tbody>
        </table></div>
      </Panel>
    </div>
  </div>
}

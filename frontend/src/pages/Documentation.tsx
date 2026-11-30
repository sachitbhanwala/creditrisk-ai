import { ExternalLink } from 'lucide-react'
import { Empty, ErrorState, Loading, PageTitle, Panel } from '../components/UI'
import { useApi } from '../services/api'
import { count, dateTime, modelNames, pct, riskNames, risks } from '../services/format'
import type { ModelInfo, Performance } from '../services/types'

export function Documentation() {
  const model = useApi<ModelInfo>('/model/info')
  const performance = useApi<Performance>(model.data?.active ? '/analytics/model-performance' : null)
  return <>
    <PageTitle title="Model documentation" description="Review the source, training configuration, intended use and limitations." />
    <div className="stack">
      <div className="two-col">
        <Panel title="Intended use">
          <div className="prose-block">
            <p>Educational decision support for predicting next-month credit card payment default. A qualified human reviewer makes any final decision.</p>
            <p>The model uses six months of account-level financial history. Inference excludes customer identifiers and demographic attributes.</p>
          </div>
        </Panel>
        <Panel title="Limitations">
          <div className="prose-block">
            <p>The source is a historical cohort from Taiwan. Performance may change across geographies, time periods and products. Use the model only for demonstrations.</p>
            <p>Risk categories and recommendations are illustrative. SHAP values describe associations in the fitted model. Sensitive attribute exclusion leaves potential proxy effects.</p>
          </div>
        </Panel>
      </div>
      {model.loading && <Loading />}
      {model.error && <ErrorState message={model.error} />}
      {model.data && !model.data.active && <Empty title="No published model card" description="A reviewed release must be active." />}
      {model.data?.active && <ModelDocumentation model={model.data} />}
      {performance.loading && <Loading />}
      {performance.error && <ErrorState message={performance.error} />}
      {performance.data && <Panel title="Offline subgroup evaluation"
        detail="Held-out false positive and false negative rates at the selected validation cutoff. Groups smaller than 30 are suppressed.">
        <div className="table-scroll"><table><thead><tr><th>Attribute</th><th>UCI group</th><th>Records</th><th>FPR</th><th>FNR</th><th>ROC-AUC</th></tr></thead>
          <tbody>{performance.data.test.segments.map(row => <tr key={row.attribute + ':' + row.group}>
            <td className="capitalize">{row.attribute}</td><td>{row.group}</td><td>{count(row.count)}</td>
            {row.suppressed ? <td colSpan={3} className="muted">Suppressed</td> :
              <><td>{pct(row.fpr)}</td><td>{pct(row.fnr)}</td><td>{row.roc_auc?.toFixed(3) ?? '—'}</td></>}
          </tr>)}</tbody></table></div>
        <p className="fine-print panel-footer">UCI categorical encodings are retained for offline analysis. Small samples and historical sampling constrain comparisons.</p>
      </Panel>}
    </div>
  </>
}

function ModelDocumentation({ model }: { model: Extract<ModelInfo, { active: true }> }) {
  const missing = Object.values(model.dataset.missing_counts).reduce((sum, value) => sum + value, 0)
  return <>
    <div className="two-col">
      <Panel title="Dataset" detail="UCI Default of Credit Card Clients"
        action={<a className="button" href={model.dataset.source} target="_blank" rel="noreferrer">Source <ExternalLink size={14} /></a>}>
        <dl className="meta model-card">
          <div><dt>Validated records</dt><dd>{count(model.dataset.rows_clean)} / {count(model.dataset.rows_raw)}</dd></div>
          <div><dt>Observed default rate</dt><dd>{pct(model.dataset.default_rate, 2)}</dd></div>
          <div><dt>Missing source cells</dt><dd>{count(missing)}</dd></div>
          <div><dt>Repeated financial inputs</dt><dd>{count(model.dataset.duplicate_model_input_rows)} rows</dd></div>
          {Object.entries(model.dataset.splits).map(([name, values]) => <div key={name}><dt className="capitalize">{name} split</dt>
            <dd>{count(values.rows)} records</dd></div>)}
          <div className="full-width"><dt>Archive SHA-256</dt><dd className="mono">{model.dataset.dataset_sha256}</dd></div>
        </dl>
      </Panel>
      <Panel title="Active model card" detail={modelNames[model.name]}>
        <dl className="meta model-card">
          <div><dt>MLflow registry version</dt><dd>{model.registry.version}</dd></div>
          <div><dt>Promoted</dt><dd>{dateTime(model.promoted_at)}</dd></div>
          <div><dt>Cross-validation folds</dt><dd>{model.config.cv_folds} grouped folds</dd></div>
          <div><dt>Random seed</dt><dd>{model.config.seed}</dd></div>
          <div><dt>False positive cost</dt><dd>{model.config.false_positive_cost}</dd></div>
          <div><dt>False negative cost</dt><dd>{model.config.false_negative_cost}</dd></div>
          <div><dt>SHAP background</dt><dd>{model.config.shap_background_size} training rows</dd></div>
          <div><dt>Model release</dt><dd className="mono">{model.version}</dd></div>
        </dl>
      </Panel>
    </div>
    <Panel title="Risk thresholds" detail="Validation cutoffs and illustrative review categories.">
      <div className="thresholds">{risks.map((risk, index) => <div key={risk}><strong>{riskNames[risk]}</strong>
        <span>{index === 0 ? 'Below ' + pct(model.boundaries[0], 2) : index === 3
          ? pct(model.boundaries[2], 2) + ' or greater' : pct(model.boundaries[index - 1], 2) + ' to below ' + pct(model.boundaries[index], 2)}</span>
      </div>)}</div>
    </Panel>
    <Panel title="Feature dictionary" detail="Shared financial features calculated during training and inference.">
      <div className="table-scroll"><table><thead><tr><th>Feature</th><th>Calculation</th><th>Source</th><th>Type</th><th>Range</th></tr></thead>
        <tbody>{model.features.map(item => <tr key={item.name}><td><strong>{item.label}</strong><br /><code>{item.name}</code></td>
          <td>{item.formula}</td><td>{item.source}</td><td>{item.dtype}</td><td>{item.range}</td></tr>)}</tbody>
      </table></div>
    </Panel>
  </>
}

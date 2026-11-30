import { Download, FileSpreadsheet, LoaderCircle, Upload } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Distribution } from '../components/Charts'
import { PredictionTable } from '../components/Predictions'
import { ErrorState, PageTitle, Panel, Stat } from '../components/UI'
import { api, saveCsv } from '../services/api'
import { count } from '../services/format'
import type { Batch as Response, ModelInfo } from '../services/types'

export function Batch() {
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<Response | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  async function template() {
    setError(null)
    try {
      const model = await api<ModelInfo>('/model/info')
      if (!model.active) throw new Error('A reviewed model is required for batch assessments')
      saveCsv('creditrisk-template.csv', [model.input_columns])
    } catch (reason) {
      setError((reason as Error).message)
    }
  }
  async function upload(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setResult(null)
    if (!file || !file.name.toLowerCase().endsWith('.csv') || file.size === 0) {
      setError('Select a nonempty .csv file')
      return
    }
    setRunning(true)
    try {
      setResult(await api<Response>('/predict/batch', { method: 'POST',
        headers: { 'Content-Type': 'text/csv' }, body: file }))
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setRunning(false)
    }
  }
  function exportResults() {
    if (!result) return
    const rows = [
      ...result.items.map(({ row, prediction: p }) => [row, p.id, p.probability, p.risk, p.recommendation, p.model_version, p.created_at, ''] as const),
      ...result.invalid_rows.map(({ row, errors }) => [row, '', '', '', '', '', '', errors.join(' | ')] as const),
    ].sort((a, b) => a[0] - b[0])
    saveCsv('creditrisk-assessments.csv', [
      ['row', 'assessment_id', 'probability', 'risk', 'recommendation', 'model_version', 'created_at', 'errors'],
      ...rows.map(row => [...row]),
    ])
  }
  return <>
    <PageTitle title="Batch assessment" description="Submit credit histories in one CSV and download a row-level report."
      actions={<button className="button" onClick={template}><Download size={16} /> CSV template</button>} />
    <div className="stack">
      <Panel title="Upload credit histories" detail="Use the CSV template headers and UTF-8 encoding.">
        <form onSubmit={upload} className="form">
          <label className="upload-area"><FileSpreadsheet size={26} /><strong>{file ? file.name : 'Choose a CSV file'}</strong>
            <span>{file ? count(file.size) + ' bytes' : 'Each row represents one credit history'}</span>
            <input type="file" accept=".csv,text/csv" disabled={running} onChange={event => {
              setFile(event.target.files?.[0] ?? null); setError(null); setResult(null)
            }} /></label>
          {error && <ErrorState message={error} />}
          <button className="button primary" type="submit" disabled={running || !file}>
            {running ? <LoaderCircle size={16} className="spin" /> : <Upload size={16} />}
            {running ? 'Processing CSV…' : 'Run batch assessment'}
          </button>
        </form>
      </Panel>
      {result && <div className="stack">
        <div className="dashboard-grid">
          <Panel title="Batch results" detail="Rows with valid inputs have been saved."
            action={<button onClick={exportResults} className="button"><Download size={16} /> Download results</button>}>
            <PredictionTable rows={result.items.map(item => item.prediction)} />
          </Panel>
          <Panel title="Risk distribution" detail="Valid rows in this upload"><Distribution distribution={result.risk_distribution} /></Panel>
        </div>
        <div className="two-col">
          <Stat label="Processed rows" value={count(result.total_rows)} hint={count(result.items.length) + ' valid'} icon={FileSpreadsheet} />
          <Stat label="Invalid rows" value={count(result.invalid_rows.length)} hint="See validation details below" icon={FileSpreadsheet} tone="amber" />
        </div>
        {result.invalid_rows.length > 0 && <Panel title="Invalid rows" detail="Row 1 is the header.">
          <div className="table-scroll"><table><thead><tr><th>CSV row</th><th>Validation issues</th></tr></thead>
            <tbody>{result.invalid_rows.map(row => <tr key={row.row}><td>{row.row}</td><td>{row.errors.join(' · ')}</td></tr>)}</tbody>
          </table></div>
        </Panel>}
      </div>}
    </div>
  </>
}

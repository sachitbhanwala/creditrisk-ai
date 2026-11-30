import { FlaskConical, LoaderCircle, Play } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { PredictionResult } from '../components/Predictions'
import { ErrorState, PageTitle, Panel } from '../components/UI'
import { api } from '../services/api'
import { inputColumns, months } from '../services/format'
import type { Assessment as Input, Detail } from '../services/types'

export function Assessment() {
  const [values, setValues] = useState<Record<string, string>>({})
  const [result, setResult] = useState<Detail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState('')
  async function sample() {
    setBusy('sample')
    setError(null)
    try {
      const example = await api<Input>('/model/sample')
      setValues(Object.fromEntries(Object.entries(example).map(([key, value]) => [key, value == null ? '' : String(value)])))
      setResult(null)
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setBusy('')
    }
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy('assessment')
    setError(null)
    setResult(null)
    try {
      const input = Object.fromEntries(inputColumns.map(key => [key, values[key]?.trim() ? Number(values[key]) : null]))
      setResult(await api<Detail>('/predict', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input),
      }))
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setBusy('')
    }
  }
  const set = (key: string, value: string) => setValues(current => ({ ...current, [key]: value }))
  return <>
    <PageTitle title="New assessment" description="Estimate next-month default risk from six months of credit history."
      actions={<button className="button" onClick={sample} disabled={!!busy}><FlaskConical size={16} />
        {busy === 'sample' ? 'Loading sample…' : 'Load UCI sample'}</button>} />
    <div className="stack">
      <Panel title="Credit history" detail="Use NT dollars. Month 1 is the most recent statement.">
        <form onSubmit={submit} className="form">
          <label className="field limit-field"><span>Credit limit (NT$)</span>
            <input type="number" required min="0.01" max="1000000000" step="any" placeholder="Enter credit limit"
              value={values.credit_limit || ''} onChange={event => set('credit_limit', event.target.value)} /></label>
          <div className="table-scroll"><table className="form-table">
            <thead><tr><th>Statement</th><th>Bill amount (NT$)</th><th>Payment amount (NT$)</th><th>Repayment status</th></tr></thead>
            <tbody>{months.map(month => <tr key={month}>
              <th scope="row">Month {month} {month === 1 && <small>Latest</small>}</th>
              {[
                { key: 'bill', name: 'Bill amount', min: -1e9, max: 1e9, step: 'any' },
                { key: 'payment', name: 'Payment amount', min: 0, max: 1e9, step: 'any' },
                { key: 'status', name: 'Repayment status', min: -2, max: 8, step: '1' },
              ].map(field => <td key={field.key}><input type="number"
                aria-label={'Month ' + month + ' ' + field.name} min={field.min} max={field.max} step={field.step}
                placeholder={field.key === 'status' ? '−2 to 8' : 'Amount'} value={values[field.key + '_' + month] ?? ''}
                onChange={event => set(field.key + '_' + month, event.target.value)} /></td>)}
            </tr>)}</tbody>
          </table></div>
          <p className="fine-print">Leave a field blank if it is unknown. Each type of history needs at least one observation. Positive status codes indicate a reported delay.</p>
          {error && <ErrorState message={error} />}
          <button type="submit" className="button primary" disabled={!!busy}>
            {busy === 'assessment' ? <LoaderCircle size={16} className="spin" /> : <Play size={16} />}
            {busy === 'assessment' ? 'Calculating assessment…' : 'Calculate assessment'}
          </button>
        </form>
      </Panel>
      {result && <PredictionResult result={result} />}
    </div>
  </>
}

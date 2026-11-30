import { Search } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { PredictionResult, PredictionTable } from '../components/Predictions'
import { ErrorState, Loading, PageTitle, Panel } from '../components/UI'
import { useApi } from '../services/api'
import { count, riskNames, risks } from '../services/format'
import type { Detail, History as Response } from '../services/types'

export function History() {
  const [filters, setFilters] = useState({ search: '', risk: '', since: '', until: '' })
  const [page, setPage] = useState(1)
  const params = new URLSearchParams({ page: String(page), page_size: '15' })
  Object.entries(filters).forEach(([key, value]) => { if (value.trim()) params.set(key, value.trim()) })
  const query = useApi<Response>('/predictions?' + params.toString())
  function filter(key: keyof typeof filters, value: string) {
    setFilters(current => ({ ...current, [key]: value }))
    setPage(1)
  }
  const pages = Math.max(1, Math.ceil((query.data?.total || 0) / 15))
  return <>
    <PageTitle title="Assessment history" description="Search and review saved predictions and their model explanations." />
    <Panel title="Recorded assessments" className="history-panel">
      <div className="filters">
        <label className="field"><span>Search</span><div className="search-field"><Search size={16} />
          <input type="search" placeholder="Assessment ID or model release" value={filters.search}
            onChange={event => filter('search', event.target.value)} /></div></label>
        <label className="field"><span>Risk category</span><select value={filters.risk}
          onChange={event => filter('risk', event.target.value)}>
          <option value="">All categories</option>{risks.map(risk => <option key={risk} value={risk}>{riskNames[risk]}</option>)}
        </select></label>
        <label className="field"><span>From date (UTC)</span><input type="date" value={filters.since}
          onChange={event => filter('since', event.target.value)} /></label>
        <label className="field"><span>To date (UTC)</span><input type="date" value={filters.until}
          onChange={event => filter('until', event.target.value)} /></label>
      </div>
      {query.loading && <Loading />}
      {query.error && <ErrorState message={query.error} />}
      {query.data && <>
        <PredictionTable rows={query.data.items} />
        <div className="pagination"><span>{count(query.data.total)} results · Page {page} of {pages}</span>
          <div><button className="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <button className="button" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button></div>
        </div>
      </>}
    </Panel>
  </>
}

export function HistoryDetail() {
  const { id } = useParams()
  const query = useApi<Detail>(id ? '/predictions/' + encodeURIComponent(id) : null)
  return <>
    <PageTitle title="Assessment detail" description="Review the recorded probability, recommendation and SHAP contributions."
      actions={<Link className="button" to="/history">Assessment history</Link>} />
    {query.loading && <Loading />}
    {query.error && <ErrorState message={query.error} />}
    {query.data && <PredictionResult result={query.data} />}
  </>
}

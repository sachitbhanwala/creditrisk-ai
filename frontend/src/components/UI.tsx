import { AlertCircle, Inbox, LoaderCircle, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { riskNames } from '../services/format'
import type { Risk } from '../services/types'

export function PageTitle({ title, description, actions }: { title: string; description: string; actions?: ReactNode }) {
  return <div className="page-title">
    <div><h1>{title}</h1><p>{description}</p></div>
    {actions && <div className="page-actions">{actions}</div>}
  </div>
}

export function Panel({ title, detail, action, children, className = '' }: {
  title: string; detail?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    <div className="panel-heading"><div><h2>{title}</h2>{detail && <p>{detail}</p>}</div>{action}</div>
    {children}
  </section>
}

export function Stat({ label, value, hint, icon: Icon, tone = 'blue' }: {
  label: string; value: ReactNode; hint: string; icon: LucideIcon; tone?: string
}) {
  return <div className="stat panel">
    <div className="stat-top"><span>{label}</span><span className={'stat-icon ' + tone}><Icon size={17} /></span></div>
    <div className="stat-value">{value}</div>
    <div className="stat-hint">{hint}</div>
  </div>
}

export function RiskBadge({ risk }: { risk: Risk }) {
  return <span className={'badge ' + risk}><span />{riskNames[risk]}</span>
}

export function Empty({ title, description }: { title: string; description?: string }) {
  return <div className="empty-state"><div className="empty-icon"><Inbox size={22} /></div>
    <strong>{title}</strong>{description && <p>{description}</p>}
  </div>
}

export function Loading() {
  return <div className="state" role="status"><LoaderCircle size={19} className="spin" /> Loading data…</div>
}

export function ErrorState({ message }: { message: string }) {
  return <div className="error-state" role="alert"><AlertCircle size={18} /> <span>{message}</span></div>
}

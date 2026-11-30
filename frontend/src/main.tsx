import {
  Activity, BarChart3, BookOpen, ChevronDown, ClipboardList, FileSpreadsheet, LayoutDashboard,
  ListChecks, LogOut, Menu, ShieldCheck, X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { Assessment } from './pages/Assessment'
import { Batch } from './pages/Batch'
import { Documentation } from './pages/Documentation'
import { History, HistoryDetail } from './pages/History'
import { Monitoring } from './pages/Monitoring'
import { Overview } from './pages/Overview'
import { Performance } from './pages/Performance'
import './styles.css'

const hosted = !['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)

const groups = [
  { label: 'Workspace', links: [
    { path: '/', label: 'Overview', icon: LayoutDashboard },
    { path: '/assess', label: 'New assessment', icon: ClipboardList },
    { path: '/batch', label: 'Batch assessment', icon: FileSpreadsheet },
    { path: '/history', label: 'Assessment history', icon: ListChecks },
  ] },
  { label: 'Model & monitoring', links: [
    { path: '/performance', label: 'Model performance', icon: BarChart3 },
    { path: '/monitoring', label: 'Monitoring', icon: Activity },
    { path: '/documentation', label: 'Documentation', icon: BookOpen },
  ] },
]

function App() {
  const [menu, setMenu] = useState(false)
  const location = useLocation()
  const path = '/' + (location.pathname.split('/')[1] || '')
  const current = groups.flatMap(group => group.links).find(item => item.path === path)
  useEffect(() => {
    document.title = (current?.label || 'Workspace') + ' · CreditRisk AI'
    setMenu(false)
    window.scrollTo(0, 0)
  }, [location.pathname, current?.label])
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    {menu && <button aria-label="Close navigation" className="mobile-overlay" onClick={() => setMenu(false)} />}
    <aside className={'sidebar ' + (menu ? 'open' : '')}>
      <Link className="brand" to="/"><span className="brand-icon"><ShieldCheck size={25} strokeWidth={1.7} /></span>
        <span><strong>CreditRisk <b>AI</b></strong><small>Credit analytics</small></span></Link>
      <nav aria-label="Main navigation">{groups.map(group => <div className="nav-group" key={group.label}>
        <p>{group.label}</p>{group.links.map(({ path, label, icon: Icon }) => <NavLink end={path === '/'} to={path} key={path}
          className={({ isActive }) => 'nav-link ' + (isActive ? 'selected' : '')}><Icon size={18} /><span>{label}</span></NavLink>)}
      </div>)}</nav>
      <div className="sidebar-footer">
        <div className="advisory"><ShieldCheck size={18} /><div><strong>Human review required</strong><p>Educational decision support</p></div></div>
      </div>
    </aside>
    <div className="main-column">
      <header className="topbar">
        <div className="breadcrumb">
          <button className="button menu-button" onClick={() => setMenu(!menu)} aria-label={menu ? 'Close navigation' : 'Open navigation'}
            aria-expanded={menu}>{menu ? <X size={18} /> : <Menu size={18} />}</button>
          <span>Workspace</span><ChevronDown size={14} className="breadcrumb-separator" />
          <strong>{current?.label || 'Overview'}</strong>
        </div>
        {hosted ? <form method="post" action="/auth/logout">
          <button className="button"><LogOut size={15} /> Sign out</button>
        </form> : <span className="workspace-pill"><i /> Local workspace</span>}
      </header>
      <main id="main-content" tabIndex={-1} className="main-content">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/assess" element={<Assessment />} />
          <Route path="/batch" element={<Batch />} />
          <Route path="/history" element={<History />} />
          <Route path="/history/:id" element={<HistoryDetail />} />
          <Route path="/performance" element={<Performance />} />
          <Route path="/monitoring" element={<Monitoring />} />
          <Route path="/documentation" element={<Documentation />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  </div>
}

createRoot(document.getElementById('root')!).render(<BrowserRouter><App /></BrowserRouter>)

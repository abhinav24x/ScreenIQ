import { Beaker, BriefcaseBusiness, ChevronRight, LayoutDashboard, PanelTop, Plus, Users } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Brand } from './components/Brand'
import { NewScreening } from './components/NewScreening'
import { Badge, Busy, errorMessage, Notice } from './components/UI'
import { CandidateDetail, CandidateTable } from './pages/Candidates'
import { CandidateScreen } from './pages/CandidateScreen'
import { Demo, UNRELATED_BRIEF } from './pages/Demo'
import { Home } from './pages/Home'
import { JobEditor } from './pages/JobEditor'
import { api, getHealth } from './services/api'
import type { AIStatus, CandidateWithJob, Job } from './types/screening'

const getRoute = () => window.location.hash.replace(/^#/, '') || '/'
const nav = [
  { path: '/', label: 'Overview', icon: LayoutDashboard },
  { path: '/jobs', label: 'Screenings', icon: BriefcaseBusiness },
  { path: '/candidates', label: 'Candidates', icon: Users },
  { path: '/demo-candidates', label: 'Demo candidates', icon: Beaker },
  { path: '/demo', label: 'Demo lab', icon: Beaker },
]

export default function App() {
  const screeningId = window.location.pathname.match(/^\/screen\/([^/]+)\/?$/)?.[1]
  return screeningId ? <CandidateScreen key={screeningId} jobId={screeningId} /> : <RecruiterApp />
}

function RecruiterApp() {
  const [route, setRoute] = useState(getRoute)
  const [jobs, setJobs] = useState<Job[]>([])
  const [candidates, setCandidates] = useState<CandidateWithJob[]>([])
  const [mode, setMode] = useState<AIStatus | null>(null)
  const [connected, setConnected] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [newOpen, setNewOpen] = useState(false)
  const [newBrief, setNewBrief] = useState<string | undefined>(undefined)
  useEffect(() => {
    const change = () => { setRoute(getRoute()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', change); return () => window.removeEventListener('hashchange', change)
  }, [])
  const refresh = useCallback(async () => {
    try {
      const list = await api.jobs()
      const people = await api.allCandidates(list)
      setJobs(list); setCandidates(people); setError(''); setConnected(true)
    } catch (e) { setError(errorMessage(e)); setConnected(false) }
    finally { setLoading(false) }
  }, [])
  useEffect(() => {
    void refresh()
    void getHealth().then(() => setConnected(true)).catch(() => setConnected(false))
    void api.aiStatus().then(setMode).catch(() => setMode(null))
  }, [refresh])
  function created(job: Job) {
    setJobs(old => [job, ...old]); setNewOpen(false)
    window.location.hash = `/jobs/${job.id}`
    void refresh()
  }
  function openNew(brief?: string) { setNewBrief(brief); setNewOpen(true) }
  const candidateId = route.match(/^\/candidates\/([^/]+)$/)?.[1]
  const candidate = candidates.find(c => c.id === candidateId)
  const active = route.startsWith('/jobs') ? '/jobs' : route === '/demo-candidates' || (candidateId && candidate?.isDemo) ? '/demo-candidates' : route.startsWith('/candidates') ? '/candidates' : route === '/demo' ? '/demo' : '/'
  const section = nav.find(item => item.path === active)!.label
  const jobId = route.match(/^\/jobs\/([^/]+)$/)?.[1]
  const job = jobs.find(j => j.id === jobId)
  return <div className="app-shell">
    <aside className="sidebar"><a className="brand-link" href="#/" aria-label="ScreenIQ overview"><Brand /></a>
      <div className="sidebar-caption">Workspace</div>
      <nav className="sidebar-nav" aria-label="Workspace navigation">{nav.map(({ path, label, icon: Icon }) =>
        <a href={`#${path}`} key={path} className={active === path ? 'nav-item selected' : 'nav-item'}><Icon size={19} strokeWidth={1.8} />{label}</a>)}</nav>
      <div className="sidebar-bottom"><span className="workspace-avatar"><PanelTop size={19} /></span><span><strong>ScreenIQ workspace</strong><small>Recruiter console</small></span></div>
    </aside>
    <div className="main-shell"><header className="topbar"><div className="breadcrumbs"><span>Workspace</span><ChevronRight size={15} /><strong>{section}</strong></div>
      <div className="topbar-status">{mode && <span className="mode-label">{mode.provider === 'development' ? 'Development mode' : 'Groq mode'}</span>}
        <Badge tone={connected ? 'green' : 'amber'}>{connected ? 'API connected' : 'API offline'}</Badge></div></header>
      <main className="content-area">
        {error && <div className="mb-5"><Notice>{error} <button className="text-link ml-2" onClick={() => { setLoading(true); void refresh() }}>Retry</button></Notice></div>}
        {loading ? <Busy /> : jobId ? (job ? <JobEditor key={job.id} job={job} candidates={candidates} onChanged={() => void refresh()} /> : <Notice>Screening not found.</Notice>) :
          candidateId ? (candidate ? <CandidateDetail key={candidate.id} candidate={candidate} mode={mode} onChanged={() => void refresh()} /> : <Notice>Candidate not found.</Notice>) :
          active === '/candidates' ? <><div className="page-heading"><div><p className="eyebrow">Workspace</p><h1>Candidates</h1><p className="muted">Review real applications and their screening evidence.</p></div></div><CandidateTable candidates={candidates.filter(c => !c.isDemo)} /></> :
          active === '/demo-candidates' ? <><div className="page-heading"><div><p className="eyebrow">Workspace</p><h1>Demo candidates</h1><p className="muted">Fictional candidates created by the demonstration lab.</p></div></div><CandidateTable candidates={candidates.filter(c => c.isDemo)} /></> :
          active === '/demo' ? <Demo onChanged={refresh} onNewBrief={() => openNew(UNRELATED_BRIEF)} /> :
          <Home jobs={jobs} candidates={candidates} overview={active === '/'} onNew={() => openNew()} />}
      </main>
    </div>
    {newOpen && <NewScreening initialBrief={newBrief} onClose={() => setNewOpen(false)} onCreated={created} />}
    <button className="mobile-create" onClick={() => openNew()} aria-label="New screening"><Plus size={20} /></button>
  </div>
}

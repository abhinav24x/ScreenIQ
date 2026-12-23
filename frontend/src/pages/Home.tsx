import { ArrowDownRight, ArrowRight, BriefcaseBusiness, ClipboardList, FileCheck2, FileText, Layers3, Plus, Users } from 'lucide-react'
import type { CandidateWithJob, Job } from '../types/screening'
import { Badge } from '../components/UI'

export function JobTable({ jobs, onNew }: { jobs: Job[]; onNew: () => void }) {
  return <div className="panel overflow-hidden">
    {jobs.length ? <div className="overflow-x-auto"><table className="data-table"><thead><tr><th>Screening project</th><th>Status</th><th>Questions</th><th></th></tr></thead>
      <tbody>{jobs.map(job => <tr key={job.id}><td><a className="table-title" href={`#/jobs/${job.id}`}><span className="table-icon"><BriefcaseBusiness size={19} /></span><span><strong>{job.title}</strong><small>{[job.company, job.location].filter(Boolean).join(' · ') || 'Screening project'}</small></span></a></td>
        <td><Badge tone={job.status === 'published' ? 'green' : 'amber'}>{job.status === 'published' ? 'Published' : 'Draft'}</Badge></td>
        <td>{job.questions.length}</td><td><a className="icon-button" href={`#/jobs/${job.id}`} aria-label={`Open ${job.title}`}><ArrowRight size={18} /></a></td></tr>)}</tbody></table></div>
      : <div className="empty-state"><span className="empty-icon"><Layers3 size={23} /></span><h3>No screening projects yet</h3>
        <p>Create a draft from a hiring brief to get started.</p><button className="btn-secondary mt-4" onClick={onNew}><Plus size={16} />Create screening</button></div>}
  </div>
}

function WorkflowArt() {
  return <div className="workflow-art" aria-hidden="true">
    <div className="art-line" />
    <div className="art-card art-card-one"><span className="art-icon"><FileText size={19} /></span><span><b>Hiring brief</b><i /><i className="short" /></span></div>
    <div className="art-card art-card-two"><span className="art-icon dark"><ClipboardList size={19} /></span><span><b>Screening flow</b><i /><i className="short" /></span><span className="art-check">✓</span></div>
    <span className="art-spark">✦</span>
  </div>
}

export function Home({ jobs, candidates, onNew, overview = true }: { jobs: Job[]; candidates: CandidateWithJob[]; onNew: () => void; overview?: boolean }) {
  if (!overview) return <><div className="page-heading"><div><p className="eyebrow">Workspace</p><h1>Screening projects</h1><p className="muted">Manage drafts and published screening flows.</p></div>
    <button className="btn-primary" onClick={onNew}><Plus size={17} />New screening</button></div><JobTable jobs={jobs} onNew={onNew} /></>
  const stats = [
    { label: 'Screening projects', value: jobs.length, icon: BriefcaseBusiness, note: 'All projects' },
    { label: 'Published flows', value: jobs.filter(j => j.status === 'published').length, icon: FileCheck2, note: 'Ready for candidates' },
    { label: 'Candidates', value: candidates.length, icon: Users, note: 'Across all projects' },
  ]
  return <>
    <div className="page-heading"><div><p className="eyebrow">Workspace overview</p><h1>Recruiter dashboard</h1><p className="muted">Your screening activity, all in one place.</p></div></div>
    <section className="hero-panel"><div className="hero-copy"><span className="hero-kicker"><span />Recruitment workspace</span>
      <h2>From hiring brief to<br className="hidden sm:block" /> screening flow.</h2>
      <p>Turn an unstructured brief into a reviewed, recruiter-approved screening experience.</p>
      <button className="btn-primary" onClick={onNew}><Plus size={17} />New screening <ArrowRight size={16} /></button></div><WorkflowArt /></section>
    <div className="stats-grid">{stats.map(({ label, value, icon: Icon, note }) => <article className="stat-card" key={label}>
      <div className="stat-top"><span className="stat-icon"><Icon size={20} /></span><ArrowDownRight size={16} className="text-slate-400" /></div>
      <div className="stat-value">{value}</div><h3>{label}</h3><p>{note}</p></article>)}</div>
    <div className="section-heading"><div><h2>Recent screening projects</h2><p className="muted">Continue a draft or review a published flow.</p></div>
      {jobs.length > 0 && <a href="#/jobs" className="text-link flex items-center gap-1">View all <ArrowRight size={15} /></a>}</div>
    <JobTable jobs={jobs.slice(0, 5)} onNew={onNew} />
  </>
}

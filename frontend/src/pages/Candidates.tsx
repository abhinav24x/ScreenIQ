import { ArrowLeft, ArrowRight, FileSearch, UserRound, Users } from 'lucide-react'
import { useState } from 'react'
import type { AIStatus, Candidate, CandidateWithJob } from '../types/screening'
import { QualitativePanel } from '../components/QualitativePanel'
import { IntegrityPanel } from '../components/IntegrityPanel'
import { Badge, errorMessage, Notice, outcomeLabel } from '../components/UI'
import { api } from '../services/api'

function readableAnswer(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'Not provided'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function readableField(key: string, labels: Record<string, string>) {
  return labels[key] || key.replace(/_/g, ' ').replace(/^./, char => char.toUpperCase())
}

export function CandidateTable({ candidates }: { candidates: CandidateWithJob[] }) {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState(() => new URLSearchParams(window.location.hash.split('?')[1]).get('status') || 'all')
  const [project, setProject] = useState('all')
  const projects = [...new Set(candidates.map(c => c.jobTitle))].sort((a, b) => a.localeCompare(b))
  const filtered = candidates.filter(c => `${c.name} ${c.jobTitle}`.toLowerCase().includes(search.trim().toLowerCase()) &&
    (project === 'all' || c.jobTitle === project) && (status === 'all' || (status === 'review'
      ? c.report?.outcome === 'needs_review' || c.report?.outcome === 'insufficient_information' : (c.report?.outcome ?? 'in_progress') === status)))
  if (!candidates.length) return <div className="panel empty-state"><span className="empty-icon"><Users size={23} /></span>
    <h3>No candidates yet</h3><p>Applications will appear here when candidates complete a published screening.</p></div>
  return <div className="panel"><div className="filter-bar"><input className="input" aria-label="Search candidates" placeholder="Search candidates or projects" value={search} onChange={e => setSearch(e.target.value)} />
    <select className="input" aria-label="Filter by project type" value={project} onChange={e => setProject(e.target.value)}><option value="all">All projects</option>{projects.map(title => <option key={title} value={title}>{title}</option>)}</select>
    <select className="input" aria-label="Filter by assessment" value={status} onChange={e => setStatus(e.target.value)}>
      <option value="all">All assessments</option><option value="in_progress">In progress</option><option value="meets">Pass</option><option value="does_not_meet">Fail</option><option value="review">All requiring review</option><option value="needs_review">Needs review</option><option value="insufficient_information">Insufficient information</option></select></div>
    {!filtered.length ? <div className="empty-state"><h3>No matching candidates</h3><button className="text-link mt-2" onClick={() => { setSearch(''); setStatus('all'); setProject('all') }}>Clear filters</button></div> : <div className="overflow-x-auto"><table className="data-table"><thead><tr><th>Candidate</th><th>Project</th><th>Assessment</th><th></th></tr></thead>
    <tbody>{filtered.map(c => <tr key={c.id}><td><a className="table-title" href={`#/candidates/${c.id}`}><span className="table-icon"><UserRound size={18} /></span><strong>{c.name}</strong></a></td>
      <td>{c.jobTitle}</td><td><Badge tone={c.report?.outcome === 'meets' ? 'green' : c.report?.outcome === 'does_not_meet' ? 'red' : 'amber'}>{c.report ? outcomeLabel(c.report.outcome) : 'In progress'}</Badge></td>
      <td><a className="icon-button" href={`#/candidates/${c.id}`} aria-label={`Review ${c.name}`}><ArrowRight size={17} /></a></td></tr>)}</tbody></table></div>}</div>
}

export function CandidateDetail({ candidate, mode, onChanged }: { candidate: CandidateWithJob; mode: AIStatus | null; onChanged: () => void }) {
  const [evaluated, setEvaluated] = useState<Candidate | null>(null)
  const [checking, setChecking] = useState(false)
  const [error, setError] = useState('')
  const current = evaluated || candidate
  const report = current.report
  const checks = Array.isArray(report?.checks) ? report.checks : []
  const responses = Array.isArray(report?.responses) ? report.responses : []
  async function checkCompletion() {
    setChecking(true); setError('')
    try { setEvaluated(await api.checkCompletion(candidate.id)); onChanged() }
    catch (e) { setError(errorMessage(e)) } finally { setChecking(false) }
  }
  return <><a href={candidate.isDemo ? '#/demo-candidates' : '#/candidates'} className="back-link"><ArrowLeft size={15} />{candidate.isDemo ? 'All demo candidates' : 'All candidates'}</a>
    <div className="page-heading"><div><p className="eyebrow">Candidate assessment</p><h1>{candidate.name}</h1><p className="muted">{candidate.jobTitle} · Application {candidate.id.slice(0, 8)}</p></div>
      <Badge tone={report?.outcome === 'meets' ? 'green' : report?.outcome === 'does_not_meet' ? 'red' : 'amber'}>{report ? outcomeLabel(report.outcome) : 'In progress'}</Badge></div>
    {!report ? <div className="panel p-6 muted">The assessment will appear when this screening is complete.</div> : <div className="space-y-5">
      {error && <Notice>{error}</Notice>}
      <section className="panel p-6"><h2 className="panel-title">Assessment summary</h2>
        <div className="summary-grid"><div className="field-box"><p className="field-hint">Outcome</p><strong>{outcomeLabel(report.outcome)}</strong></div>
          <div className="field-box"><p className="field-hint">Completion</p><strong>{report.completion ? `${report.completion.percentage}%` : 'Unavailable'}</strong></div>
          <div className="field-box"><p className="field-hint">Answer relevance</p><strong>{report.qualitative?.relevance_score !== undefined ? `${report.qualitative.relevance_score}%` : report.qualitative?.status === 'pending' ? 'Pending review' : 'Unavailable'}</strong></div>
          <div className="field-box"><p className="field-hint">Checks to review</p><strong>{checks.filter(c => c.state === 'review' || c.state === 'missing').length}</strong></div></div>
      </section>
      <section className="panel p-6"><h2 className="panel-title">Screening completion</h2>
        {report.completion ? <p className="muted mb-3">{report.completion.answered} of {report.completion.total} answered · {report.completion.percentage}% complete · Minimum {report.completion.minimum_percent}%</p>
          : <p className="muted mb-3">This older assessment has no saved completion calculation.</p>}
        <button className="btn-secondary" disabled={checking} onClick={() => void checkCompletion()}>{checking ? 'Checking…' : 'Recheck completion'}</button>
      </section>
      {report.facts && Object.keys(report.facts).length > 0 && <section className="panel p-6"><h2 className="panel-title">Screening details</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(report.facts).map(([key, value]) => <div className="field-box" key={key}>
          <p className="field-hint capitalize">{key.replace(/_/g, ' ')}</p><strong className="text-sm text-[#294332]">{typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)}</strong></div>)}</div></section>}
      <section className="panel p-6"><h2 className="panel-title"><FileSearch size={19} />Eligibility checks</h2><p className="muted mb-4">Rule-based checks for recruiter review. Final decisions remain with the recruiter.</p>
        {checks.length ? checks.map((check, i) => <div className="check-row" key={i}><div><strong>{check.rule.replace(/_/g, ' ')}</strong><p className="muted">{check.reason}</p>
          <p className="evidence">Evidence · {Object.entries(check.evidence).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${String(v ?? 'Not provided')}`).join(' · ')}</p></div>
          <Badge tone={check.state === 'pass' ? 'green' : check.state === 'fail' ? 'red' : 'amber'}>{check.state}</Badge></div>) : <p className="muted">No mandatory checks configured.</p>}
      </section>
      <IntegrityPanel integrity={report.integrity} responses={responses} />
      <QualitativePanel candidate={current} mode={mode} onEvaluated={c => { setEvaluated(c); onChanged() }} />
      <section className="panel p-6"><h2 className="panel-title">Original responses</h2>{responses.map(r => {
        const labels = candidate.questionFieldLabels[r.question_id] || {}
        const grouped = r.answer !== null && typeof r.answer === 'object' && !Array.isArray(r.answer)
        return <div className="check-row" key={r.question_id}><div className="w-full"><strong>{r.question}</strong>
          {grouped ? <div className="mt-3 grid gap-2 sm:grid-cols-2">{Object.entries(r.answer as Record<string, unknown>).map(([key, value]) => <div className="field-box" key={key}>
            <p className="field-hint">{readableField(key, labels)}</p><strong className="text-sm text-[#294332]">{readableAnswer(value)}</strong>
          </div>)}</div> : <p className="evidence whitespace-pre-wrap">{readableAnswer(r.answer)}</p>}
        </div></div>
      })}</section>
    </div>}</>
}

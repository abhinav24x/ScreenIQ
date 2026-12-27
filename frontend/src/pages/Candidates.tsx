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

function formatDateTime(value: string | null | undefined) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })
}

export function CandidateTable({ candidates }: { candidates: CandidateWithJob[] }) {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState(() => new URLSearchParams(window.location.hash.split('?')[1]).get('status') || 'all')
  const [project, setProject] = useState('all')
  const [run, setRun] = useState('all')
  const projects = [...new Set(candidates.map(c => c.jobTitle))].sort((a, b) => a.localeCompare(b))
  const projectCandidates = candidates.filter(c => project === 'all' || c.jobTitle === project)
  const runs = [...new Map(projectCandidates.map(c => [c.job_id, c])).values()]
    .sort((a, b) => b.jobCreatedAt.localeCompare(a.jobCreatedAt))
  const runLabel = (candidate: CandidateWithJob) => `${formatDateTime(candidate.jobCreatedAt)} · ${candidate.job_id.slice(0, 8)}`
  const filtered = candidates.filter(c => `${c.name} ${c.jobTitle}`.toLowerCase().includes(search.trim().toLowerCase()) &&
    (project === 'all' || c.jobTitle === project) && (run === 'all' || c.job_id === run) && (status === 'all' || (status === 'review'
      ? c.report?.outcome === 'needs_review' || c.report?.outcome === 'insufficient_information' : (c.report?.outcome ?? 'in_progress') === status)))
  const activeFilters = [
    search.trim() && `Search: “${search.trim()}”`,
    project !== 'all' && `Screening: ${project}`,
    run !== 'all' && `Run: ${runs.find(item => item.job_id === run) ? runLabel(runs.find(item => item.job_id === run)!) : run.slice(0, 8)}`,
    status !== 'all' && `Assessment: ${status.replace(/_/g, ' ')}`,
  ].filter(Boolean) as string[]
  const resetFilters = () => { setSearch(''); setStatus('all'); setProject('all'); setRun('all') }
  if (!candidates.length) return <div className="panel empty-state"><span className="empty-icon"><Users size={23} /></span>
    <h3>No candidates yet</h3><p>Applications will appear here when candidates complete a published screening.</p></div>
  return <div className="panel"><div className="filter-bar"><input className="input" aria-label="Search candidates" placeholder="Search candidates or projects" value={search} onChange={e => setSearch(e.target.value)} />
    <select className="input" aria-label="Filter by screening type" value={project} onChange={e => { setProject(e.target.value); setRun('all') }}><option value="all">All screening types</option>{projects.map(title => <option key={title} value={title}>{title}</option>)}</select>
    <select className="input" aria-label="Filter by screening run" value={run} onChange={e => setRun(e.target.value)}><option value="all">All runs</option>{runs.map(item => <option key={item.job_id} value={item.job_id}>{runLabel(item)}</option>)}</select>
    <select className="input" aria-label="Filter by assessment" value={status} onChange={e => setStatus(e.target.value)}>
      <option value="all">All assessments</option><option value="in_progress">In progress</option><option value="meets">Pass</option><option value="does_not_meet">Fail</option><option value="review">All requiring review</option><option value="needs_review">Needs review</option><option value="insufficient_information">Insufficient information</option></select></div>
    {!filtered.length ? <div className="empty-state"><h3>No candidates match these filters</h3><p>{activeFilters.length ? activeFilters.join(' · ') : 'Try a different search or assessment filter.'}</p><button className="btn-secondary mt-4" onClick={resetFilters}>Clear filters</button></div> : <div className="overflow-x-auto"><table className="data-table"><thead><tr><th>Candidate</th><th>Project</th><th>Activity</th><th>Assessment</th><th></th></tr></thead>
    <tbody>{filtered.map(c => <tr key={c.id}><td><a className="table-title" href={`#/candidates/${c.id}`}><span className="table-icon"><UserRound size={18} /></span><strong>{c.name}</strong></a></td>
      <td>{c.jobTitle}</td><td><span className="block text-xs font-medium text-[#41574a]">{c.submitted_at ? 'Submitted' : 'Started'}</span><span className="text-xs text-slate-500">{formatDateTime(c.submitted_at || c.created_at)}</span></td>
      <td><Badge tone={c.report?.outcome === 'meets' ? 'green' : c.report?.outcome === 'does_not_meet' ? 'red' : 'amber'}>{c.report ? outcomeLabel(c.report.outcome) : 'In progress'}</Badge></td>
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
      <section id="candidate-summary" className="panel p-6"><h2 className="panel-title">Assessment summary</h2>
        <nav aria-label="Jump to report section" className="mb-4 flex flex-wrap gap-x-4 gap-y-2">
          {[['eligibility-checks', 'Eligibility'], ['answer-relevance', 'Answer relevance'], ['original-responses', 'Original responses']].map(([id, title]) =>
            <button key={id} className="text-link" onClick={() => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>{title}</button>)}
        </nav>
        <div className="summary-grid"><div className="field-box"><p className="field-hint">Outcome</p><strong>{outcomeLabel(report.outcome)}</strong></div>
          <div className="field-box"><p className="field-hint">Completion</p><strong>{report.completion ? `${report.completion.percentage}%` : 'Unavailable'}</strong></div>
          <div className="field-box"><p className="field-hint">Answer relevance</p><strong>{report.qualitative?.relevance_score !== undefined ? `${report.qualitative.relevance_score}%` : report.qualitative?.status === 'pending' ? 'Pending review' : 'Unavailable'}</strong></div>
          <div className="field-box"><p className="field-hint">Checks to review</p><strong>{checks.filter(c => c.state === 'review' || c.state === 'missing').length}</strong></div></div>
      </section>
      <details className="panel p-6"><summary className="panel-title mb-3 cursor-pointer">Screening completion</summary>
        {report.completion ? <p className="muted mb-3">{report.completion.answered} of {report.completion.total} answered · {report.completion.percentage}% complete · Minimum {report.completion.minimum_percent}%</p>
          : <p className="muted mb-3">This older assessment has no saved completion calculation.</p>}
        <button className="btn-secondary" disabled={checking} onClick={() => void checkCompletion()}>{checking ? 'Checking…' : 'Recheck completion'}</button>
      </details>
      {report.facts && Object.keys(report.facts).length > 0 && <details className="panel p-6"><summary className="panel-title mb-3 cursor-pointer">Screening details</summary>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(report.facts).map(([key, value]) => <div className="field-box" key={key}>
          <p className="field-hint capitalize">{key.replace(/_/g, ' ')}</p><strong className="text-sm text-[#294332]">{typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)}</strong></div>)}</div></details>}
      <details id="eligibility-checks" open className="panel p-6"><summary className="panel-title mb-3 cursor-pointer"><FileSearch size={19} />Eligibility checks</summary><p className="muted mb-4">Rule-based checks for recruiter review. Final decisions remain with the recruiter.</p>
        {checks.length ? checks.map((check, i) => <div className="check-row" key={i}><div><strong>{check.rule.replace(/_/g, ' ')}</strong><p className="muted">{check.reason}</p>
          <p className="evidence">Evidence · {Object.entries(check.evidence).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${String(v ?? 'Not provided')}`).join(' · ')}</p></div>
          <Badge tone={check.state === 'pass' ? 'green' : check.state === 'fail' ? 'red' : 'amber'}>{check.state}</Badge></div>) : <p className="muted">No mandatory checks configured.</p>}
      </details>
      <IntegrityPanel integrity={report.integrity} responses={responses} />
      <QualitativePanel candidate={current} mode={mode} onEvaluated={c => { setEvaluated(c); onChanged() }} />
      <details id="original-responses" className="panel p-6"><summary className="panel-title mb-3 cursor-pointer">Original responses</summary>{responses.map(r => {
        const labels = candidate.questionFieldLabels[r.question_id] || {}
        const grouped = r.answer !== null && typeof r.answer === 'object' && !Array.isArray(r.answer)
        return <div className="check-row" key={r.question_id}><div className="w-full"><strong>{r.question}</strong>
          {grouped ? <div className="mt-3 grid gap-2 sm:grid-cols-2">{Object.entries(r.answer as Record<string, unknown>).map(([key, value]) => <div className="field-box" key={key}>
            <p className="field-hint">{readableField(key, labels)}</p><div className="flex items-center gap-2">{typeof value === 'boolean'
              ? <Badge tone={value ? 'green' : 'neutral'}>{value ? 'Yes' : 'No'}</Badge>
              : <strong className="text-sm text-[#294332]">{readableAnswer(value)}</strong>}
              {value === null || value === undefined || value === '' ? <Badge tone="amber">Missing</Badge> : null}</div>
          </div>)}</div> : <p className="evidence whitespace-pre-wrap">{readableAnswer(r.answer)}</p>}
        </div></div>
      })}</details>
    </div>}</>
}

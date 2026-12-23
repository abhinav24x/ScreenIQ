import { ArrowLeft, Check, Eye, FileText, Link2, MessageSquare, Rocket, Save, Sparkles, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge, errorMessage, Notice } from '../components/UI'
import { Preview } from '../components/Preview'
import { QuestionEditor } from '../components/QuestionEditor'
import { ShareScreening } from '../components/ShareScreening'
import { api } from '../services/api'
import { questionInput, type CandidateWithJob, type Job, type JobInput, type QuestionInput, type Requirements, type Rules } from '../types/screening'
import { CandidateTable } from './Candidates'

const toInput = (job: Job): JobInput => ({ title: job.title, company: job.company, location: job.location, brief: job.brief, requirements: job.requirements })

function ListInput({ label, value, onChange }: { label: string; value: string[]; onChange: (v: string[]) => void }) {
  return <div><label className="label">{label}</label><textarea className="input min-h-20" value={value.join('\n')} onChange={e => onChange(e.target.value.split('\n'))} /><p className="field-hint">One item per line</p></div>
}

function RequirementsForm({ value, onChange, disabled }: { value: JobInput; onChange: (v: JobInput) => void; disabled: boolean }) {
  const r = value.requirements
  const setR = (patch: Partial<Requirements>) => onChange({ ...value, requirements: { ...r, ...patch } })
  const setRules = (patch: Partial<Rules>) => setR({ rules: { ...r.rules, ...patch } })
  const number = (v: string) => v === '' ? null : Number(v)
  return <fieldset disabled={disabled} className="space-y-5">
    <section className="panel p-6"><h2 className="panel-title"><FileText size={19} />Project details</h2>
      <div className="form-grid"><div><label className="label">Job title</label><input className="input" value={value.title} onChange={e => onChange({ ...value, title: e.target.value })} /></div>
        <div><label className="label">Company</label><input className="input" value={value.company} onChange={e => onChange({ ...value, company: e.target.value })} /></div>
        <div><label className="label">Location</label><input className="input" value={value.location} onChange={e => onChange({ ...value, location: e.target.value })} /></div>
        <div><label className="label">Openings</label><input className="input" type="number" min={1} value={r.openings} onChange={e => setR({ openings: Number(e.target.value) })} /></div></div>
      <div className="mt-5"><label className="label">Hiring brief</label><textarea className="input min-h-36" value={value.brief} onChange={e => onChange({ ...value, brief: e.target.value })} /></div>
    </section>
    {(r.ambiguities.length > 0 || r.inappropriate_criteria.length > 0) && <section className="panel review-panel p-6"><h2 className="panel-title">Review before publishing</h2>
      {r.ambiguities.length > 0 && <><p className="label">Ambiguities</p><ul className="review-list">{r.ambiguities.map((a, i) => <li key={i}>{a}</li>)}</ul>
        {r.proposed_interpretation && <p className="my-3 text-sm text-slate-700"><strong>Proposed interpretation</strong> · {r.proposed_interpretation}</p>}
        <label className="label">Recruiter-approved interpretation</label><textarea className="input" placeholder="Record your decision and configure the rules below." value={r.ambiguity_resolution} onChange={e => setR({ ambiguity_resolution: e.target.value })} /></>}
      {r.inappropriate_criteria.length > 0 && <><p className="label mt-4">Excluded criteria</p><ul className="review-list">{r.inappropriate_criteria.map((a, i) => <li key={i}>{a}</li>)}</ul></>}
    </section>}
    <section className="panel p-6"><h2 className="panel-title">Structured requirements</h2>
      <div className="form-grid"><ListInput label="Mandatory requirements" value={r.mandatory} onChange={mandatory => setR({ mandatory })} />
        <ListInput label="Preferred requirements" value={r.preferred} onChange={preferred => setR({ preferred })} />
        <div><label className="label">Experience</label><textarea className="input" value={r.experience} onChange={e => setR({ experience: e.target.value })} /></div>
        <div><label className="label">Availability</label><textarea className="input" value={r.availability} onChange={e => setR({ availability: e.target.value })} /></div>
        <ListInput label="Languages" value={r.languages} onChange={languages => setR({ languages })} />
        <ListInput label="Behavioural assessment" value={r.behavioural} onChange={behavioural => setR({ behavioural })} />
        <div><label className="label">Question limit</label><input className="input" type="number" min={1} max={5} value={r.max_questions} onChange={e => setR({ max_questions: Number(e.target.value) })} /></div>
        <label className="check-label"><input type="checkbox" checked={r.salary_requested} onChange={e => setR({ salary_requested: e.target.checked })} />Ask salary expectations</label></div>
    </section>
    <section className="panel p-6"><h2 className="panel-title">Eligibility rules</h2><p className="muted mb-4">These settings drive deterministic checks. Leave uncertain thresholds empty for review.</p>
      <div className="form-grid"><label className="check-label"><input type="checkbox" checked={r.rules.require_rotating_shifts} onChange={e => setRules({ require_rotating_shifts: e.target.checked })} />Require rotating shifts</label>
        <label className="check-label"><input type="checkbox" checked={r.rules.require_weekends} onChange={e => setRules({ require_weekends: e.target.checked })} />Require weekends</label>
        {(['min_experience_years', 'banking_min_years', 'salary_ceiling'] as const).map(key => <div key={key}><label className="label">{{ min_experience_years: 'Minimum experience (years)', banking_min_years: 'Banking exception (years)', salary_ceiling: 'Confidential salary ceiling' }[key]}</label>
          <input type="number" min="0" step="any" className="input" value={r.rules[key] ?? ''} onChange={e => setRules({ [key]: number(e.target.value) })} /></div>)}
        <div><label className="label">Fresher eligibility</label><select className="input" value={r.rules.allow_freshers === null ? '' : String(r.rules.allow_freshers)} onChange={e => setRules({ allow_freshers: e.target.value === '' ? null : e.target.value === 'true' })}>
          <option value="">Needs review</option><option value="true">Allowed</option><option value="false">Not allowed</option></select></div>
        <div><label className="label">Required language</label><input className="input" value={r.rules.required_language ?? ''} onChange={e => setRules({ required_language: e.target.value || null })} /></div>
      </div>
    </section>
  </fieldset>
}

type Tab = 'brief' | 'questions' | 'candidates'
export function JobEditor({ job, candidates, onChanged }: { job: Job; candidates: CandidateWithJob[]; onChanged: () => void }) {
  const [current, setCurrent] = useState(job)
  const [form, setForm] = useState<JobInput>(() => toInput(job))
  const [questions, setQuestions] = useState<QuestionInput[]>(() => job.questions.map(questionInput))
  const [tab, setTab] = useState<Tab>('brief')
  const [preview, setPreview] = useState(false)
  const [share, setShare] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const editable = current.status === 'draft'
  useEffect(() => {
    const guard = (e: BeforeUnloadEvent) => { if (dirty) { e.preventDefault(); e.returnValue = '' } }
    const guardLink = (e: MouseEvent) => {
      const link = e.target instanceof Element ? e.target.closest('a[href^="#/"]') : null
      if (dirty && link && link.getAttribute('href') !== window.location.hash && !window.confirm('Leave this draft and discard unsaved changes?')) {
        e.preventDefault(); e.stopPropagation()
      }
    }
    window.addEventListener('beforeunload', guard)
    document.addEventListener('click', guardLink, true)
    return () => { window.removeEventListener('beforeunload', guard); document.removeEventListener('click', guardLink, true) }
  }, [dirty])
  function accept(next: Job) {
    setCurrent(next); setForm(toInput(next)); setQuestions(next.questions.map(questionInput)); setDirty(false); onChanged()
  }
  async function run(action: () => Promise<void>) {
    setBusy(true); setError(''); setMessage('')
    try { await action() } catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  async function persist() {
    await api.updateJob(job.id, form)
    return api.questions(job.id, questions)
  }
  function save() { void run(async () => { accept(await persist()); setMessage('Draft saved.') }) }
  function generate() {
    if (questions.length && !window.confirm('Replace the current questions with a new generated set?')) return
    void run(async () => { await api.updateJob(job.id, form); const result = await api.generate(job.id); accept(result.job); setTab('questions'); setMessage(`Questions generated in ${result.provider} mode. Review before publishing.`) })
  }
  function analyze() {
    if (!window.confirm('Analyze the brief again? This replaces the current requirements and questions.')) return
    void run(async () => { await api.updateJob(job.id, form); const result = await api.reanalyze(job.id); accept(result.job); setMessage(`Brief analyzed in ${result.provider} mode.`) })
  }
  function publish() {
    if (!window.confirm('Publish this reviewed flow? Published questions and requirements cannot be edited.')) return
    void run(async () => { await persist(); accept(await api.publish(job.id)); setMessage('Screening published.') })
  }
  return <><a className="back-link" href="#/jobs"><ArrowLeft size={15} />Screening projects</a>
    <div className="page-heading"><div><p className="eyebrow">Screening project</p><h1>{form.title || 'Untitled screening'}</h1><p className="muted">{[form.company, form.location].filter(Boolean).join(' · ') || 'Recruiter workspace'}</p></div>
      <Badge tone={editable ? 'amber' : 'green'}>{editable ? 'Draft' : 'Published'}</Badge></div>
    {error && <div className="mb-4"><Notice>{error}</Notice></div>}{message && <div className="mb-4"><Notice success>{message}</Notice></div>}
    <div className="editor-toolbar"><div className="tabs">{([
      ['brief', 'Requirements', FileText], ['questions', 'Questions', MessageSquare], ['candidates', 'Candidates', Users],
    ] as const).map(([id, label, Icon]) => <button key={id} className={tab === id ? 'tab active' : 'tab'} onClick={() => setTab(id)}><Icon size={16} />{label}</button>)}</div>
      <div className="flex flex-wrap gap-2"><button className="btn-secondary" disabled={!questions.length || busy} onClick={() => setPreview(true)}><Eye size={16} />Preview</button>
        {!editable && <button className="btn-primary" onClick={() => setShare(true)}><Link2 size={16} />Share link</button>}
        {editable && <><button className="btn-secondary" disabled={busy} onClick={save}><Save size={16} />Save</button>
          <button className="btn-primary" disabled={busy || !questions.length} onClick={publish}><Rocket size={16} />Publish</button></>}</div></div>
    <div className="mt-5" aria-busy={busy}>
      {dirty && <p className="field-hint mb-3">Unsaved changes</p>}
      {tab === 'brief' && <><div className="mb-4 flex flex-wrap gap-2">{editable && <><button className="btn-secondary" disabled={busy} onClick={analyze}><Sparkles size={16} />Analyze brief again</button>
        <button className="btn-primary" disabled={busy} onClick={generate}><Sparkles size={16} />Generate questions</button></>}</div>
        <RequirementsForm value={form} disabled={!editable || busy} onChange={v => { setForm(v); setDirty(true) }} /></>}
      {tab === 'questions' && <><div className="section-heading mt-0"><div><h2>Screening questions</h2><p className="muted">{questions.length} of {form.requirements.max_questions} questions</p></div>
        {editable && <button className="btn-secondary" disabled={busy} onClick={generate}><Sparkles size={16} />Generate</button>}</div>
        <QuestionEditor questions={questions} limit={form.requirements.max_questions} readOnly={!editable || busy} onChange={v => { setQuestions(v); setDirty(true) }} /></>}
      {tab === 'candidates' && <CandidateTable candidates={candidates.filter(c => c.job_id === job.id)} />}
    </div>
    {preview && <Preview title={form.title} questions={questions} onClose={() => setPreview(false)} />}
    {share && <ShareScreening jobId={job.id} onClose={() => setShare(false)} />}
    {busy && <div className="working-indicator"><Check size={15} />Working on your changes…</div>}
  </>
}

import { ArrowLeft, Check, Eye, FileText, Link2, MessageSquare, Rocket, Save, Sparkles, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge, errorMessage, Notice } from '../components/UI'
import { Preview } from '../components/Preview'
import { QuestionEditor } from '../components/QuestionEditor'
import { EligibilityRules } from '../components/EligibilityRules'
import { ShareScreening } from '../components/ShareScreening'
import { api } from '../services/api'
import { questionInput, type CandidateWithJob, type Job, type JobInput, type QuestionCoverageGap, type QuestionInput, type Requirements, type Rules } from '../types/screening'
import { CandidateTable } from './Candidates'

const toInput = (job: Job): JobInput => ({ title: job.title, company: job.company, location: job.location, brief: job.brief, requirements: job.requirements })
type LocalDraft = { form: JobInput; questions: QuestionInput[] }
const draftKey = (id: string) => `screeniq:editor-draft:${id}`
function readLocalDraft(id: string): LocalDraft | null {
  try {
    const raw = sessionStorage.getItem(draftKey(id))
    if (!raw) return null
    const draft = JSON.parse(raw) as LocalDraft
    return draft.form?.requirements?.rules && Array.isArray(draft.questions) ? draft : null
  } catch { return null }
}
function clearLocalDraft(id: string) {
  try { sessionStorage.removeItem(draftKey(id)) } catch { /* Storage may be unavailable. */ }
}

function ListInput({ label, value, onChange }: { label: string; value: string[]; onChange: (v: string[]) => void }) {
  return <div><label className="label">{label}</label><textarea className="input min-h-20" value={value.join('\n')} onChange={e => onChange(e.target.value.split('\n'))} /><p className="field-hint">One item per line</p></div>
}

function RequirementsForm({ value, onChange, disabled, questionSafetyMax }: { value: JobInput; onChange: (v: JobInput) => void; disabled: boolean; questionSafetyMax?: number }) {
  const r = value.requirements
  const setR = (patch: Partial<Requirements>) => onChange({ ...value, requirements: { ...r, ...patch } })
  const setRules = (patch: Partial<Rules>) => setR({ rules: { ...r.rules, ...patch } })
  const number = (v: string) => v === '' ? null : Number(v)
  return <fieldset disabled={disabled} className="space-y-5">
    <section className="panel p-6"><h2 className="panel-title"><FileText size={19} />Project details</h2>
      <div className="form-grid"><div><label className="label" htmlFor="job-title">Job title</label><input id="job-title" className="input" value={value.title} onChange={e => onChange({ ...value, title: e.target.value })} />
        {(!value.title.trim() || value.title === 'Draft role' || value.title.length > 80) && <p className="inline-help">Enter a short role title, such as Customer Service Officer.</p>}</div>
        <div><label className="label">Company</label><input className="input" value={value.company} onChange={e => onChange({ ...value, company: e.target.value })} /></div>
        <div><label className="label">Location</label><input className="input" value={value.location} onChange={e => onChange({ ...value, location: e.target.value })} /></div>
        <div><label className="label">Openings</label><input className="input" type="number" min={1} value={r.openings} onChange={e => setR({ openings: Number(e.target.value) })} /></div></div>
      <div className="mt-5"><label className="label">Hiring brief</label><textarea className="input min-h-36" value={value.brief} onChange={e => onChange({ ...value, brief: e.target.value })} /></div>
    </section>
    {(r.ambiguities.length > 0 || r.inappropriate_criteria.length > 0) && <section className="panel review-panel p-6"><h2 className="panel-title">Review before publishing</h2>
      {r.ambiguities.length > 0 && <><p className="label">Ambiguities</p><ul className="review-list">{r.ambiguities.map((a, i) => <li key={i}>{a}</li>)}</ul>
        {r.proposed_interpretation && <p className="my-3 text-sm text-slate-700"><strong>Proposed interpretation</strong> · {r.proposed_interpretation}</p>}
        <label className="label" htmlFor="ambiguity-resolution">Recruiter-approved interpretation</label><textarea id="ambiguity-resolution" className="input" placeholder="Record your decision and configure the rules below." value={r.ambiguity_resolution} onChange={e => setR({ ambiguity_resolution: e.target.value })} />
        {!r.ambiguity_resolution.trim() && <p className="inline-help">Record your decision before publishing.</p>}</>}
      {r.inappropriate_criteria.length > 0 && <><p className="label mt-4">Excluded criteria</p><ul className="review-list">{r.inappropriate_criteria.map((a, i) => <li key={i}>{a}</li>)}</ul></>}
    </section>}
    <section className="panel p-6"><h2 className="panel-title">Structured requirements</h2>
      <div className="form-grid"><ListInput label="Mandatory requirements" value={r.mandatory} onChange={mandatory => setR({ mandatory })} />
        <ListInput label="Preferred requirements" value={r.preferred} onChange={preferred => setR({ preferred })} />
        <div><label className="label">Experience</label><textarea className="input" value={r.experience} onChange={e => setR({ experience: e.target.value })} /></div>
        <div><label className="label">Availability</label><textarea className="input" value={r.availability} onChange={e => setR({ availability: e.target.value })} /></div>
        <ListInput label="Languages" value={r.languages} onChange={languages => setR({ languages })} />
        <ListInput label="Behavioural assessment" value={r.behavioural} onChange={behavioural => setR({ behavioural })} />
        <div><label className="label">Question count</label><input className="input" type="number" min={1} max={questionSafetyMax} step={1}
          value={r.max_questions} onChange={e => {
            const count = Number(e.target.value)
            if (Number.isInteger(count) && count >= 1 && (questionSafetyMax === undefined || count <= questionSafetyMax)) setR({ max_questions: count })
          }} /><p className="field-hint">{questionSafetyMax ? `System maximum: ${questionSafetyMax}` : 'Default: 5'}</p></div>
        <label className="check-label"><input type="checkbox" checked={r.salary_requested} onChange={e => setR({ salary_requested: e.target.checked })} />Ask salary expectations</label></div>
    </section>
    <EligibilityRules rules={r.rules} onChange={rules => setR({ rules })} />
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
  const [questionSafetyMax, setQuestionSafetyMax] = useState<number>()
  const [missingQuestionRules, setMissingQuestionRules] = useState<QuestionCoverageGap[]>([])
  const [recovery, setRecovery] = useState<LocalDraft | null>(() => job.status === 'draft' ? readLocalDraft(job.id) : null)
  const [localSaved, setLocalSaved] = useState(false)
  const [previewed, setPreviewed] = useState(false)
  const editable = current.status === 'draft'
  useEffect(() => {
    if (!dirty || !editable) return
    const timer = window.setTimeout(() => {
      try { sessionStorage.setItem(draftKey(job.id), JSON.stringify({ form, questions })); setLocalSaved(true) }
      catch { setLocalSaved(false) }
    }, 700)
    return () => window.clearTimeout(timer)
  }, [dirty, editable, form, questions, job.id])
  useEffect(() => {
    let active = true
    void api.aiStatus().then(status => { if (active) setQuestionSafetyMax(status.question_safety_max) }).catch(() => {})
    return () => { active = false }
  }, [])
  useEffect(() => {
    let active = true
    void api.questionValidation(job.id).then(result => { if (active) setMissingQuestionRules(result.missing_rules) }).catch(() => {})
    return () => { active = false }
  }, [job.id])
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
    clearLocalDraft(job.id); setRecovery(null); setLocalSaved(false)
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
  function save() { void run(async () => {
    accept(await persist())
    const validation = await api.questionValidation(job.id)
    setMissingQuestionRules(validation.missing_rules)
    setMessage(validation.ready ? 'Draft saved. Every configured rule has an unconditional question.'
      : `Draft saved. Missing unconditional questions: ${validation.missing_rules.map(rule => rule.label).join(', ')}.`)
  }) }
  function generate(keepCurrent = true) {
    if (questions.length && !window.confirm(keepCurrent
      ? 'Keep the current questions and generate questions for remaining slots?'
      : 'Replace all current questions with a newly generated set?')) return
    void run(async () => {
      await api.updateJob(job.id, form)
      const result = await api.generate(job.id, keepCurrent ? questions : [])
      accept(result.job); setTab('questions')
      const validation = await api.questionValidation(job.id)
      setMissingQuestionRules(validation.missing_rules)
      setMessage(keepCurrent
        ? `Questions generated in ${result.provider} mode. Existing questions were kept; review the generated questions before publishing.`
        : `Questions regenerated in ${result.provider} mode. Review them before publishing.`)
    })
  }
  function analyze() {
    if (!window.confirm('Analyze the brief again? This replaces the current requirements and questions.')) return
    void run(async () => { await api.updateJob(job.id, form); const result = await api.reanalyze(job.id); accept(result.job); setMissingQuestionRules([]); setMessage(`Brief analyzed in ${result.provider} mode.`) })
  }
  function publish() {
    if (!window.confirm('Publish this reviewed flow? Published questions and requirements cannot be edited.')) return
    void run(async () => { await persist(); accept(await api.publish(job.id)); setMessage('Screening published.') })
  }
  const checklist = [
    { label: 'Job title and hiring brief', done: !!form.title.trim() && !!form.brief.trim(), action: () => setTab('brief') },
    { label: 'Ambiguities resolved', done: !form.requirements.ambiguities.length || !!form.requirements.ambiguity_resolution.trim(), action: () => setTab('brief') },
    { label: 'Questions configured', done: questions.length > 0 && questions.length <= form.requirements.max_questions && questions.every(q => !!q.text.trim()), action: () => setTab('questions') },
  ]
  const ready = checklist.every(item => item.done)
  return <><a className="back-link" href="#/jobs"><ArrowLeft size={15} />Screening projects</a>
    <div className="page-heading"><div><p className="eyebrow">Screening project</p><h1>{form.title || 'Untitled screening'}</h1><p className="muted">{[form.company, form.location].filter(Boolean).join(' · ') || 'Recruiter workspace'}</p></div>
      <Badge tone={editable ? 'amber' : 'green'}>{editable ? 'Draft' : 'Published'}</Badge></div>
    {error && <div className="mb-4"><Notice>{error}</Notice></div>}{message && <div className="mb-4"><Notice success>{message}</Notice></div>}
    {recovery && <div className="mb-4"><Notice>Unsaved edits from this browser tab are available.
      <button className="text-link ml-2" onClick={() => { setForm(recovery.form); setQuestions(recovery.questions); setDirty(true); setRecovery(null) }}>Restore edits</button>
      <button className="text-link ml-2" onClick={() => { clearLocalDraft(job.id); setRecovery(null) }}>Discard local copy</button></Notice></div>}
    {editable && <nav className="workflow-steps" aria-label="Screening workflow">
      {[
        { label: 'Requirements', active: tab === 'brief', click: () => setTab('brief') },
        { label: 'Questions', active: tab === 'questions', click: () => setTab('questions') },
        { label: 'Preview', active: preview, click: () => { setPreviewed(true); setPreview(true) }, disabled: !questions.length },
        { label: 'Publish', active: false, click: publish, disabled: !ready || busy },
      ].map((step, i) => <button key={step.label} className={step.active ? 'workflow-step current' : 'workflow-step'} disabled={step.disabled} onClick={step.click}>
        <span>{i + 1}</span>{step.label}</button>)}
    </nav>}
    <div className="editor-toolbar sticky top-16 z-[9] bg-[#f5f7f5] pt-3"><div className="tabs">{([
      ['brief', 'Requirements', FileText], ['questions', 'Questions', MessageSquare], ['candidates', 'Candidates', Users],
    ] as const).map(([id, label, Icon]) => <button key={id} className={tab === id ? 'tab active' : 'tab'} onClick={() => setTab(id)}><Icon size={16} />{label}</button>)}</div>
      <div className="flex flex-wrap gap-2"><button className="btn-secondary" disabled={!questions.length || busy} onClick={() => setPreview(true)}><Eye size={16} />Preview</button>
        {!editable && <button className="btn-primary" onClick={() => setShare(true)}><Link2 size={16} />Share link</button>}
        {editable && <><button className="btn-secondary" disabled={busy} onClick={save}><Save size={16} />Save</button>
          <button className="btn-primary" disabled={busy || !questions.length} onClick={publish}><Rocket size={16} />Publish</button></>}</div></div>
    <div className="mt-5" aria-busy={busy}>
      <p className="field-hint mb-3" role="status">{dirty ? (localSaved ? 'Edits saved in this tab · Save to update the project' : 'Unsaved project changes') : 'Project saved'}</p>
      {editable && tab !== 'candidates' && <section className="panel mb-5 p-4"><h2 className="font-semibold">Publish checklist</h2>
        <div className="mt-2 flex flex-wrap gap-x-5 gap-y-2">{checklist.map(item => <button key={item.label} onClick={item.action} className={item.done ? 'checklist-done' : 'checklist-pending'}>
          {item.done ? '✓' : '○'} {item.label}</button>)}</div>
        {!ready && <p className="field-hint mt-2">Complete the remaining items before publishing.</p>}
        {previewed && <p className="field-hint mt-2">Candidate preview opened.</p>}
      </section>}
      {tab === 'brief' && <><div className="mb-4 flex flex-wrap gap-2">{editable && <><button className="btn-secondary" disabled={busy} onClick={analyze}><Sparkles size={16} />Analyze brief again</button>
        <button className="btn-primary" disabled={busy} onClick={() => generate()}><Sparkles size={16} />Generate questions</button></>}</div>
        <RequirementsForm value={form} disabled={!editable || busy} questionSafetyMax={questionSafetyMax} onChange={v => {
          if (v.title !== form.title || v.brief !== form.brief) {
            v = { ...v, requirements: { ...v.requirements, rules: { ...v.requirements.rules,
              criteria: (v.requirements.rules.criteria ?? []).map(c => ({ ...c, approved: false })) } } }
          }
          setForm(v); setDirty(true)
        }} /></>}
      {tab === 'questions' && <><div className="section-heading mt-0"><div><h2>Screening questions</h2><p className="muted">{questions.length} of {form.requirements.max_questions} questions</p></div>
        {editable && <div className="flex flex-wrap gap-2"><button className="btn-secondary" disabled={busy} onClick={() => generate()}><Sparkles size={16} />Generate remaining</button>
          {!!questions.length && <button className="text-link" disabled={busy} onClick={() => generate(false)}>Regenerate all</button>}</div>}</div>
        <QuestionEditor questions={questions} rules={form.requirements.rules} limit={form.requirements.max_questions} missingRules={missingQuestionRules} readOnly={!editable || busy} onChange={v => { setQuestions(v); setDirty(true) }} /></>}
      {tab === 'candidates' && <CandidateTable candidates={candidates.filter(c => c.job_id === job.id)} />}
    </div>
    {preview && <Preview title={form.title} questions={questions} onClose={() => setPreview(false)} />}
    {share && <ShareScreening jobId={job.id} onClose={() => setShare(false)} />}
    {busy && <div className="working-indicator"><Check size={15} />Working on your changes…</div>}
  </>
}

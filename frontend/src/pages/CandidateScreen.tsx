import { ArrowRight, BriefcaseBusiness, CheckCircle2, Clock3, MapPin, MessageSquare, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Brand } from '../components/Brand'
import { QuestionAnswer, type AnswerValue } from '../components/Preview'
import { Busy, errorMessage, Notice } from '../components/UI'
import { api, ApiError } from '../services/api'
import type { AnswerActivity, ScreeningInfo, ScreeningSession } from '../types/screening'

const storageKey = (jobId: string) => `screeniq:application:${jobId}`
function savedId(jobId: string): string | null {
  try { return localStorage.getItem(storageKey(jobId)) } catch { return null }
}
function remember(jobId: string, id: string | null) {
  try { if (id) localStorage.setItem(storageKey(jobId), id); else localStorage.removeItem(storageKey(jobId)) } catch { /* Manual resume remains available. */ }
}

function formatAnswer(value: AnswerValue, labels: Record<string, string>) {
  if (value === null) return 'Needs clarification'
  if (typeof value === 'object') return Object.entries(value).map(([k, v]) => `${labels[k] || k} · ${v === null ? 'Needs clarification' : typeof v === 'boolean' ? v ? 'Yes' : 'No' : v}`).join('\n')
  return typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)
}

export function CandidateScreen({ jobId }: { jobId: string }) {
  const [info, setInfo] = useState<ScreeningInfo | null>(null)
  const [session, setSession] = useState<ScreeningSession | null>(null)
  const [name, setName] = useState('')
  const [resumeId, setResumeId] = useState('')
  const [resumeOpen, setResumeOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const details = await api.screeningInfo(jobId)
      setInfo(details)
      const id = savedId(jobId)
      if (id) {
        try {
          const existing = await api.application(id)
          if (existing.job_id === jobId) setSession(existing)
          else remember(jobId, null)
        } catch (e) {
          if (e instanceof ApiError && e.status === 404) remember(jobId, null)
          else throw e
        }
      }
    } catch (e) { setError(errorMessage(e)) }
    finally { setLoading(false) }
  }, [jobId])
  useEffect(() => { void load() }, [load])
  async function start() {
    if (!name.trim()) { setError('Enter your name to begin.'); return }
    setBusy(true); setError('')
    try { const next = await api.startScreening(jobId, name.trim()); remember(jobId, next.id); setSession(next) }
    catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  async function resume() {
    setBusy(true); setError('')
    try {
      const next = await api.application(resumeId.trim())
      if (next.job_id !== jobId) throw new Error('This application belongs to a different screening.')
      remember(jobId, next.id); setSession(next); setResumeOpen(false)
    } catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  async function submit(value: AnswerValue, activity: AnswerActivity) {
    if (!session?.next_question || busy) return
    const questionId = session.next_question.id
    setBusy(true); setError(''); setNotice('')
    try { setSession(await api.answer(session.id, questionId, value, activity)) }
    catch (e) {
      // A lost response can occur after the server has saved the answer.
      try {
        const latest = await api.application(session.id)
        if (latest.next_question?.id !== questionId) { setSession(latest); setNotice('Your previous answer was saved.') }
        else setError(errorMessage(e))
      } catch { setError('Could not confirm the save. Check your connection and try again.') }
    } finally { setBusy(false) }
  }
  async function finishEarly() {
    if (!session || !window.confirm('Finish now? Unanswered questions will count toward the completion policy.')) return
    setBusy(true); setError('')
    try { setSession(await api.finish(session.id)) }
    catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  function reset() {
    remember(jobId, null); setSession(null); setName(''); setResumeId(''); setResumeOpen(false); setError(''); setNotice('')
  }
  return <div className="candidate-shell"><header className="candidate-header"><div className="candidate-header-inner"><Brand /><span>Candidate screening</span></div></header>
    <main className="candidate-content">
      {loading ? <Busy label="Loading screening" /> : !info ? <div className="panel p-6"><Notice>{error || 'Screening not found.'}</Notice>
        <button className="btn-secondary mt-4" onClick={() => void load()}><RotateCcw size={16} />Try again</button></div> : <>
        <div className="candidate-intro"><p className="eyebrow">Recruitment screening</p><h1>{info.title}</h1>
          <div className="candidate-meta">{info.company && <span><BriefcaseBusiness size={15} />{info.company}</span>}{info.location && <span><MapPin size={15} />{info.location}</span>}
            <span><MessageSquare size={15} />Up to {info.question_count} questions</span></div></div>
        {error && <div className="mb-4"><Notice>{error}</Notice></div>}{notice && <div className="mb-4"><Notice success>{notice}</Notice></div>}
        {!session ? <section className="panel candidate-card"><span className="candidate-icon"><MessageSquare size={23} /></span>
          <h2>Start your screening</h2><p className="muted mt-2">Answer a few questions about your experience and availability. Your answers are saved as you continue.</p>
          <form className="mt-6 space-y-4" onSubmit={e => { e.preventDefault(); void start() }}>
            <div><label className="label" htmlFor="candidate-name">Your name</label><input id="candidate-name" className="input" autoComplete="name" required maxLength={200} value={name} onChange={e => setName(e.target.value)} /></div>
            <button className="btn-primary" disabled={busy} type="submit">{busy ? 'Starting…' : 'Begin screening'} <ArrowRight size={16} /></button>
          </form>
          <div className="mt-6 border-t border-slate-200 pt-4"><button className="text-link" onClick={() => setResumeOpen(!resumeOpen)}>{resumeOpen ? 'Hide resume option' : 'Resume an existing application'}</button>
            {resumeOpen && <form className="mt-3 space-y-3" onSubmit={e => { e.preventDefault(); void resume() }}><label className="label" htmlFor="resume-id">Application ID</label>
              <input id="resume-id" className="input" required value={resumeId} onChange={e => setResumeId(e.target.value)} />
              <button className="btn-secondary" disabled={busy}>Resume</button></form>}</div>
        </section> : session.status === 'complete' ? <section className="panel candidate-card text-center">
          <span className="candidate-icon mx-auto"><CheckCircle2 size={25} /></span><h2>Screening complete</h2>
          <p className="muted mt-2">Your responses have been submitted for recruiter review. You can close this page.</p>
          <p className="mt-5 break-all text-xs text-slate-500">Application ID · {session.id}</p>
          <button className="btn-secondary mt-5" onClick={reset}>Start another application</button>
        </section> : <section className="panel candidate-chat">
          <div className="chat-header"><div className="flex items-center justify-between gap-3"><strong>Screening conversation</strong><span className="text-xs font-medium text-slate-500">{session.answered} of {session.total} answered</span></div>
            <div className="progress-track mt-3"><span style={{ width: `${session.total ? (session.submitted ?? session.answered) / session.total * 100 : 0}%` }} /></div></div>
          <div className="chat-body space-y-5">
            {session.messages.map(message => <div key={message.question_id} className="space-y-2"><div className="chat-bubble">{message.question}</div>
              <div className="answer-bubble">{formatAnswer(message.answer, message.field_labels)}</div></div>)}
            {session.next_question && <div className="space-y-4"><div className="chat-bubble">{session.next_question.text}</div>
              <QuestionAnswer key={session.next_question.id} question={session.next_question} onSubmit={(v, activity) => void submit(v, activity)} disabled={busy}
                submitLabel={(session.submitted ?? session.answered) + 1 === session.total ? 'Submit answer' : 'Save and continue'} /></div>}
          </div>
          <div className="chat-footer"><Clock3 size={14} />Answers are saved after each step. Keep your application ID to resume.
            <span className="block break-all pl-5 text-xs text-slate-500">{session.id}</span></div>
          <div className="px-5 pb-5"><button className="text-link" disabled={busy} onClick={() => void finishEarly()}>Finish screening now</button></div>
        </section>}
      </>}
    </main><footer className="candidate-footer">ScreenIQ · Recruitment screening</footer>
  </div>
}

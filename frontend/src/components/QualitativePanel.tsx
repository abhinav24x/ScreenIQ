import { Brain, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { api } from '../services/api'
import type { AIStatus, Candidate, QualitativeReport } from '../types/screening'
import { Badge, errorMessage, Modal, Notice } from './UI'

const label = (value?: string) => (value || 'unknown').replace(/_/g, ' ').replace(/^./, c => c.toUpperCase())

export function QualitativePanel({ candidate, mode, onEvaluated }: {
  candidate: Candidate; mode: AIStatus | null; onEvaluated: (c: Candidate) => void
}) {
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const report: QualitativeReport | undefined = candidate.report?.qualitative
  const assessments = Array.isArray(report?.assessments) ? report.assessments : []
  async function evaluate() {
    setBusy(true); setError(''); setConfirm(false)
    try { onEvaluated(await api.evaluateCandidate(candidate.id)) }
    catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  const run = () => mode?.provider === 'development' ? void evaluate() : setConfirm(true)
  return <section id="answer-relevance" className="panel p-6"><div className="mb-4 flex flex-wrap items-start justify-between gap-3">
    <div><h2 className="panel-title mb-1"><Brain size={19} />Qualitative assessment</h2><p className="muted">Evidence from open-ended responses for recruiter review.</p></div>
    {report?.status !== 'not_applicable' && <button className="btn-secondary" disabled={busy || !mode} onClick={run}>
      <RefreshCw size={16} />{busy ? 'Evaluating…' : report?.status === 'complete' ? 'Run again' : 'Evaluate responses'}</button>}
  </div>
    {error && <div className="mb-4"><Notice>{error}</Notice></div>}
    {report?.status === 'not_applicable' ? <p className="muted">{report.reason === 'incomplete_screening' ? 'Screening completion is below the minimum. Qualitative evaluation was skipped.' : 'No open-ended responses were available for qualitative evaluation.'}</p> :
      report?.status !== 'complete' ? <p className="muted">Evaluation is pending. The candidate remains under review until open-ended answers are checked for relevance.</p> : <>
        <div className="mb-4 flex flex-wrap items-center gap-2"><Badge tone={report.relevance_summary?.uncertain ? 'amber' : (report.relevance_score ?? 0) < 50 ? 'red' : 'green'}>Evaluation complete</Badge>
          <span className="text-xs text-slate-500">Answer relevance · {report.relevance_score ?? 0}%</span>
          <span className="text-xs text-slate-500">{report.provider === 'development'
            ? report.relevance_summary?.uncertain === 0 ? 'Development mode · scripted demo fixture' : 'Development mode · semantic classification unavailable'
            : `${label(report.provider || 'AI')} · ${report.model || 'model'}`}</span></div>
        {assessments.map(a => {
          const relevance = a.relevance || 'uncertain'
          return <article key={a.source_id} className="field-box mb-4">
          <h3 className="mb-3 font-semibold">{report.sources?.find(s => s.source_id === a.source_id)?.question || 'Response'}</h3>
          <div className="check-row"><div><strong>Answer relevance · {label(relevance)}</strong><p className="muted">{a.relevance_reason}</p></div>
            <Badge tone={relevance === 'relevant' ? 'green' : relevance === 'irrelevant' ? 'red' : 'amber'}>{label(relevance)}</Badge></div>
          {(a.qualities || []).map((q, i) => <div key={i} className="check-row"><div><strong>{label(q.quality)}</strong><p className="muted">{q.assessment}</p>
            {(q.evidence || []).map((quote, j) => <blockquote className="evidence" key={j}>“{quote}”</blockquote>)}</div><Badge tone={q.support === 'supported' ? 'green' : 'amber'}>{q.support}</Badge></div>)}
          {([['Strengths', a.strengths || []], ['Concerns', a.concerns || []]] as const).map(([title, findings]) => findings.length > 0 && <div key={title} className="mt-3"><h4 className="label">{title}</h4>
            {findings.map((f, i) => <div key={i} className="mb-2"><p className="muted">{f.description}</p><blockquote className="evidence">“{f.evidence}”</blockquote></div>)}</div>)}
          {(a.missing_information || []).length > 0 && <div className="mt-3"><h4 className="label">Missing information</h4><ul className="list-disc pl-5 text-sm text-slate-600">{(a.missing_information || []).map((m, i) => <li key={i}>{m}</li>)}</ul></div>}
          <p className="field-hint mt-3">Uncertainty · {label(a.uncertainty)} &nbsp;|&nbsp; {a.recommendation === 'clarify_with_candidate' ? 'Clarify with candidate' : 'Recruiter review'}</p>
        </article>
        })}
        <p className="muted">Qualitative observations are model interpretations. Mandatory eligibility results remain governed by the configured rules.</p>
      </>}
    {confirm && <Modal title="Evaluate responses" onClose={() => setConfirm(false)}>
      <p className="muted">This sends the screening questions and open-ended answers to the configured AI service. Groq is primary; Gemini may receive the same information if a transient Groq failure triggers fallback. Answers may contain personal information. Confirm that this processing is appropriate before continuing.</p>
      <div className="modal-actions"><button className="btn-secondary" onClick={() => setConfirm(false)}>Cancel</button>
        <button className="btn-primary" onClick={() => void evaluate()}>Send for evaluation</button></div>
    </Modal>}
  </section>
}

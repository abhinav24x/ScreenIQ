import type { IntegrityReport, Report } from '../types/screening'
import { Badge } from './UI'

export function IntegrityPanel({ integrity, responses }: { integrity?: IntegrityReport; responses: Report['responses'] }) {
  return <section className="panel p-6"><h2 className="panel-title">Response Integrity</h2>
    <p className="muted mb-4">Descriptive activity indicators only. They do not affect the assessment outcome.</p>
    {!integrity ? <p className="muted">Temporary integrity information is unavailable for this screening.</p> : <>
      <div className="mb-4 flex flex-wrap items-center gap-3"><Badge tone={integrity.label === 'Review recommended' ? 'amber' : 'green'}>{integrity.label}</Badge>
        <span className="muted">Total paste events · {integrity.total_paste_events}</span></div>
      {integrity.session_flags.map(flag => <p className="muted mb-2" key={flag.code}>{flag.reason}</p>)}
      {integrity.questions.map(q => <div className="check-row" key={q.question_id}><div>
        <strong>{responses.find(r => r.question_id === q.question_id)?.question || 'Question'}</strong>
        <p className="muted">{q.paste_count} paste events · {q.response_seconds == null ? 'Duration unavailable' : `${q.response_seconds}s response duration`}</p>
        {q.flags.map(flag => <p className="evidence" key={flag.code}>{flag.reason}</p>)}
      </div></div>)}
    </>}
    <p className="field-hint mt-4">Activity is temporary and is not saved in historical reports.</p>
  </section>
}

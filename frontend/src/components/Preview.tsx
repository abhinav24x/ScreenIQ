import { ArrowRight, CheckCircle2, RotateCcw } from 'lucide-react'
import { useRef, useState } from 'react'
import type { AnswerActivity, PublicQuestion, QuestionInput, SimpleType } from '../types/screening'
import { Modal } from './UI'

type ScalarAnswer = boolean | number | string | null
export type AnswerValue = ScalarAnswer | Record<string, ScalarAnswer>

export function SimpleAnswer({ type, options, value, onChange, label }: { type: SimpleType; options: string[]; value: boolean | number | string; onChange: (v: boolean | number | string) => void; label: string }) {
  if (type === 'yes_no') return <select aria-label={label} required className="input" value={typeof value === 'boolean' ? String(value) : ''} onChange={e => onChange(e.target.value === 'true')}>
    <option value="">Select an answer</option><option value="true">Yes</option><option value="false">No</option></select>
  if (type === 'multiple_choice') return <select aria-label={label} required className="input" value={String(value)} onChange={e => onChange(e.target.value)}>
    <option value="">Select an option</option>{options.map((o, i) => <option key={i} value={o}>{o}</option>)}</select>
  if (type === 'long_text') return <textarea aria-label={label} required className="input min-h-28" value={String(value)} onChange={e => onChange(e.target.value)} maxLength={10000} />
  if (type === 'numeric') return <input aria-label={label} required type="number" min="0" step="any" className="input" value={String(value)} onChange={e => onChange(e.target.value === '' ? '' : Number(e.target.value))} />
  return <input aria-label={label} required className="input" value={String(value)} onChange={e => onChange(e.target.value)} maxLength={10000} />
}

function AnswerField({ type, options, value, onChange, label }: { type: SimpleType; options: string[]; value: ScalarAnswer | undefined; onChange: (v: ScalarAnswer) => void; label: string }) {
  return <div className="space-y-2">
    {value !== null && <SimpleAnswer type={type} options={options} value={value ?? ''} onChange={onChange} label={label} />}
    <label className="check-label"><input type="checkbox" checked={value === null}
      onChange={e => onChange(e.target.checked ? null : '')} />Unable to answer / needs clarification</label>
  </div>
}

export function QuestionAnswer({ question, onSubmit, disabled = false, submitLabel = 'Continue' }: {
  question: Pick<PublicQuestion, 'text' | 'answer_type' | 'options' | 'fields'>; onSubmit: (v: AnswerValue, activity: AnswerActivity) => void; disabled?: boolean; submitLabel?: string
}) {
  const activity = useRef<AnswerActivity>({ displayed_at: new Date().toISOString(), first_interaction_at: null,
    submitted_at: '', paste_count: 0, largest_paste_characters: null })
  function interact() {
    if (!activity.current.first_interaction_at) activity.current.first_interaction_at = new Date().toISOString()
  }
  const [value, setValue] = useState<ScalarAnswer>('')
  const [fields, setFields] = useState<Record<string, ScalarAnswer>>({})
  const [error, setError] = useState('')
  return <form onSubmit={e => {
    e.preventDefault()
    const values = question.answer_type === 'structured' ? question.fields.map(f => fields[f.key]) : [value]
    if (values.some(v => v === undefined || (typeof v === 'string' && !v.trim()))) { setError('Please complete each answer field.'); return }
    setError(''); onSubmit(question.answer_type === 'structured' ? fields : value,
      { ...activity.current, submitted_at: new Date().toISOString() })
  }} onChange={interact} onFocus={interact} onPaste={e => {
    interact()
    activity.current.paste_count += 1
    const size = e.clipboardData.getData('text/plain').length
    activity.current.largest_paste_characters = Math.max(activity.current.largest_paste_characters ?? 0, size)
  }} className="space-y-4"><fieldset disabled={disabled} className="space-y-4">
    {question.answer_type === 'structured' ? question.fields.map(f => <div key={f.key}><p className="label">{f.label}</p>
      <AnswerField label={f.label} type={f.answer_type} options={f.options} value={fields[f.key]} onChange={v => setFields(old => ({ ...old, [f.key]: v }))} /></div>) :
      <AnswerField label={question.text} type={question.answer_type} options={question.options} value={value} onChange={setValue} />}
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    <button className="btn-primary" type="submit">{disabled ? 'Saving…' : submitLabel} <ArrowRight size={16} /></button>
  </fieldset>
  </form>
}

export function Preview({ title, questions, onClose }: { title: string; questions: QuestionInput[]; onClose: () => void }) {
  const [answers, setAnswers] = useState<Record<number, AnswerValue>>({})
  const active: number[] = []
  questions.forEach((q, i) => { if (!q.branch || (active.includes(q.branch.question_position) && answers[q.branch.question_position] === q.branch.equals)) active.push(i) })
  const next = active.find(i => answers[i] === undefined)
  return <Modal title="Candidate preview" onClose={onClose}>
    <p className="muted mb-5">Preview only. Answers are not saved.</p>
    <div className="preview-shell"><div className="mb-4 flex items-center justify-between gap-3"><strong>{title}</strong><span className="text-xs text-slate-500">{Object.keys(answers).length} answered</span></div>
      <div className="progress-track"><span style={{ width: `${active.length ? Object.keys(answers).length / active.length * 100 : 0}%` }} /></div>
      {next === undefined ? <div className="py-8 text-center"><CheckCircle2 className="mx-auto mb-3 text-emerald-700" /><h3 className="font-semibold">Preview complete</h3></div> :
        <div className="mt-5"><div className="chat-bubble">{questions[next].text || 'Question text'}</div><div className="mt-4"><QuestionAnswer key={next} question={questions[next]} onSubmit={v => setAnswers(old => ({ ...old, [next]: v }))} /></div></div>}
    </div>
    <div className="modal-actions"><button className="btn-secondary" onClick={() => setAnswers({})}><RotateCcw size={15} />Restart preview</button></div>
  </Modal>
}

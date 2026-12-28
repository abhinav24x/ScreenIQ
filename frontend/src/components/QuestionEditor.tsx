import { ArrowDown, ArrowUp, ChevronDown, ChevronUp, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { emptyQuestion, type AnswerType, type QuestionCoverageGap, type QuestionField, type QuestionInput, type Rules, type Signal, type SimpleType } from '../types/screening'
import { Notice } from './UI'

const types: AnswerType[] = ['yes_no', 'multiple_choice', 'numeric', 'short_text', 'long_text', 'structured']
const signals: Signal[] = ['general', 'experience_years', 'banking_experience', 'rotating_shifts', 'weekends', 'salary', 'language']
const typeLabel = (value: string) => ({ yes_no: 'Yes / No', multiple_choice: 'Multiple choice', numeric: 'Numeric', short_text: 'Short text', long_text: 'Long text', structured: 'Grouped fields' }[value] || value)
const signalLabel = (value: string) => value === 'general' ? 'General response' : value.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase())

function SelectType({ value, onChange, simple = false }: { value: AnswerType; onChange: (v: AnswerType) => void; simple?: boolean }) {
  return <select className="input" value={value} onChange={e => onChange(e.target.value as AnswerType)}>
    {types.filter(t => !simple || t !== 'structured').map(t => <option value={t} key={t}>{typeLabel(t)}</option>)}
  </select>
}
function SelectSignal({ value, rules, onChange }: { value: Signal; rules: Rules; onChange: (v: Signal) => void }) {
  const available = signals.filter(s => s !== 'banking_experience' || rules.banking_min_years !== null)
  return <select className="input" value={value} onChange={e => onChange(e.target.value as Signal)}>
    {available.map(s => <option value={s} key={s}>{signalLabel(s)}</option>)}
    {(rules.criteria ?? []).map(c => <option value={`criterion:${c.id}`} key={c.id}>{c.label}</option>)}
    {!available.includes(value) && !(rules.criteria ?? []).some(c => value === `criterion:${c.id}`) &&
      <option value={value}>Unconfigured signal · {value}</option>}
  </select>
}
const blankField = (index: number): QuestionField => ({ key: `field_${index + 1}`, label: '', answer_type: 'short_text', signal: 'general', options: [] })

export function QuestionEditor({ questions, rules, limit, missingRules, onChange, readOnly }: { questions: QuestionInput[]; rules: Rules; limit: number; missingRules: QuestionCoverageGap[]; onChange: (q: QuestionInput[]) => void; readOnly: boolean }) {
  const [warning, setWarning] = useState('')
  const [collapsed, setCollapsed] = useState<number[]>([])
  function update(index: number, patch: Partial<QuestionInput>) {
    onChange(questions.map((q, i) => i === index ? { ...q, ...patch } : q))
  }
  function reorder(from: number, to: number) {
    setCollapsed([])
    const order = questions.map((_, i) => i)
    ;[order[from], order[to]] = [order[to], order[from]]
    const next = order.map(old => {
      const q = questions[old]
      return q.branch ? { ...q, branch: { ...q.branch, question_position: order.indexOf(q.branch.question_position) } } : q
    })
    if (next.some((q, i) => q.branch && q.branch.question_position >= i)) {
      setWarning('Move the parent question before its conditional follow-up.'); return
    }
    setWarning(''); onChange(next)
  }
  function remove(index: number) {
    setCollapsed([])
    let cleared = false
    const next = questions.filter((_, i) => i !== index).map(q => {
      if (!q.branch) return q
      if (q.branch.question_position === index) { cleared = true; return { ...q, branch: null } }
      return { ...q, branch: { ...q.branch, question_position: q.branch.question_position > index ? q.branch.question_position - 1 : q.branch.question_position } }
    })
    setWarning(cleared ? 'A follow-up became unconditional because its parent was removed. Review its branching.' : '')
    onChange(next)
  }
  function updateField(index: number, fieldIndex: number, patch: Partial<QuestionField>) {
    update(index, { fields: questions[index].fields.map((f, i) => i === fieldIndex ? { ...f, ...patch } : f) })
  }
  function addRuleQuestion(rule: QuestionCoverageGap) {
    const text = rule.signal === 'salary' ? 'What are your salary expectations?'
      : rule.signal === 'language' ? `Which languages can you use professionally, including ${rule.label.replace(/^Required language: /, '')}?`
        : rule.answer_type === 'numeric' ? `How many years of experience do you have with ${rule.label}?`
          : rule.answer_type === 'yes_no' ? `Can you meet this requirement: ${rule.label}?`
            : `Describe your experience with ${rule.label}.`
    onChange([...questions, { ...emptyQuestion(), text, signal: rule.signal, answer_type: rule.answer_type }])
  }
  return <div className="space-y-4">
    {warning && <Notice>{warning}</Notice>}
    {!!missingRules.length && <section className="panel review-panel p-5" aria-live="polite">
      <h3 className="font-semibold">Question configuration incomplete</h3>
      <p className="muted mt-1">Each configured rule needs an unconditional question with its matching screening signal.</p>
      <p className="field-hint mt-1">This list refreshes after you save the questions.</p>
      <ul className="mt-3 space-y-2">{missingRules.map(rule => <li key={rule.signal} className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span><strong>{rule.label}</strong>: no unconditional question assigned.</span>
        <button type="button" className="text-link" disabled={readOnly || questions.length >= limit} onClick={() => addRuleQuestion(rule)}>Add mapped question</button>
      </li>)}</ul>
      {questions.length >= limit && <p className="field-hint mt-3">Increase the question limit or remove another question to add missing coverage.</p>}
    </section>}
    {!!questions.length && <div className="flex justify-end gap-4"><button className="text-link" onClick={() => setCollapsed([])}>Expand all</button>
      <button className="text-link" onClick={() => setCollapsed(questions.map((_, i) => i))}>Collapse all</button></div>}
    <fieldset disabled={readOnly} className="space-y-4">
      {questions.map((q, i) => <article className="panel p-5 md:p-6" key={i}>
        <div className="mb-4 flex items-center justify-between gap-2"><button type="button" className="question-number inline-flex items-center gap-1" aria-expanded={!collapsed.includes(i)}
          onClick={() => setCollapsed(old => old.includes(i) ? old.filter(n => n !== i) : [...old, i])}>Question {i + 1} {collapsed.includes(i) ? <ChevronDown size={15} /> : <ChevronUp size={15} />}</button>
          <div className="flex gap-1"><button className="icon-button" title="Move up" disabled={i === 0} onClick={() => reorder(i, i - 1)}><ArrowUp size={16} /></button>
            <button className="icon-button" title="Move down" disabled={i === questions.length - 1} onClick={() => reorder(i, i + 1)}><ArrowDown size={16} /></button>
            <button className="icon-button danger" title="Delete question" onClick={() => remove(i)}><Trash2 size={16} /></button></div></div>
        {collapsed.includes(i) ? <p className="muted truncate">{q.text || 'Untitled question'}</p> : <>
        <label className="label" htmlFor={`question-${i}`}>Question text</label>
        <textarea id={`question-${i}`} className="input min-h-20" value={q.text} onChange={e => update(i, { text: e.target.value })} />
        <div className="form-grid mt-4"><div><label className="label">Answer type</label><SelectType value={q.answer_type} onChange={kind => update(i, {
          answer_type: kind, signal: kind === 'structured' ? 'general' : q.signal,
          fields: kind === 'structured' ? (q.fields.length ? q.fields : [blankField(0), blankField(1)]) : [],
        })} /></div>
          {q.answer_type !== 'structured' && <div><label className="label">Screening signal</label><SelectSignal value={q.signal} rules={rules} onChange={signal => update(i, { signal })} />
            {(rules.criteria ?? []).length > 0 && <p className="field-hint mt-2">For a role-specific rule such as Python or RAG, choose its named criterion. Experience years only maps to the general experience rule.</p>}</div>}</div>
        {q.answer_type === 'multiple_choice' && <div className="mt-4"><label className="label">Options, one per line</label><textarea className="input" value={q.options.join('\n')} onChange={e => update(i, { options: e.target.value.split('\n') })} /></div>}
        {q.answer_type === 'structured' && <div className="mt-5 space-y-3"><p className="label">Grouped answer fields</p>
          {q.fields.map((f, j) => <div className="field-box" key={j}>
            <div className="form-grid"><div><label className="label">Field label</label><input className="input" value={f.label} onChange={e => updateField(i, j, { label: e.target.value })} /></div>
              <div><label className="label">Field key</label><input className="input" value={f.key} onChange={e => updateField(i, j, { key: e.target.value })} /></div>
              <div><label className="label">Type</label><SelectType simple value={f.answer_type} onChange={v => updateField(i, j, { answer_type: v as SimpleType })} /></div>
              <div><label className="label">Signal</label><SelectSignal value={f.signal} rules={rules} onChange={signal => updateField(i, j, { signal })} /></div></div>
            {f.answer_type === 'multiple_choice' && <div className="mt-3"><label className="label">Options, one per line</label><textarea className="input" value={f.options.join('\n')} onChange={e => updateField(i, j, { options: e.target.value.split('\n') })} /></div>}
            <button className="text-link mt-3" disabled={q.fields.length <= 2} onClick={() => update(i, { fields: q.fields.filter((_, n) => n !== j) })}>Remove field</button>
          </div>)}
          <button className="btn-secondary" disabled={q.fields.length >= 8} onClick={() => {
            let n = q.fields.length; while (q.fields.some(f => f.key === `field_${n + 1}`)) n++
            update(i, { fields: [...q.fields, blankField(n)] })
          }}><Plus size={15} />Add field</button></div>}
        {i > 0 && <div className="mt-5 border-t border-slate-100 pt-4"><label className="flex items-center gap-2 text-sm font-medium text-slate-700">
          <input type="checkbox" checked={!!q.branch} onChange={e => {
            const parent = questions.findIndex((p, n) => n < i && p.answer_type !== 'structured')
            if (e.target.checked && parent < 0) { setWarning('A branch needs an earlier simple question.'); return }
            update(i, { branch: e.target.checked ? { question_position: parent, equals: questions[parent].answer_type === 'yes_no' ? true : questions[parent].answer_type === 'numeric' ? 0 : '' } : null })
          }} />Conditional follow-up</label>
          {q.branch && <div className="form-grid mt-3"><div><label className="label">Earlier question</label><select className="input" value={q.branch.question_position} onChange={e => {
            const p = Number(e.target.value); update(i, { branch: { question_position: p, equals: questions[p].answer_type === 'yes_no' ? true : questions[p].answer_type === 'numeric' ? 0 : '' } })
          }}>{questions.map((p, n) => n < i && p.answer_type !== 'structured' && <option key={n} value={n}>Question {n + 1}</option>)}</select></div>
            <div><label className="label">Answer equals</label>{questions[q.branch.question_position]?.answer_type === 'yes_no' ?
              <select className="input" value={String(q.branch.equals)} onChange={e => update(i, { branch: { ...q.branch!, equals: e.target.value === 'true' } })}><option value="true">Yes</option><option value="false">No</option></select> :
              <input className="input" type={questions[q.branch.question_position]?.answer_type === 'numeric' ? 'number' : 'text'} value={String(q.branch.equals)} onChange={e => update(i, { branch: { ...q.branch!, equals: questions[q.branch!.question_position]?.answer_type === 'numeric' ? Number(e.target.value) : e.target.value } })} />}</div></div>}
        </div>}</>}
      </article>)}
      <button className="btn-secondary" disabled={questions.length >= limit} onClick={() => onChange([...questions, emptyQuestion()])}><Plus size={16} />Add question</button>
    </fieldset>
  </div>
}

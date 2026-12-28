import { useState } from 'react'
import type { EligibilityCriterion, Rules } from '../types/screening'

export function EligibilityRules({ rules, onChange }: { rules: Rules; onChange: (rules: Rules) => void }) {
  const [showSalary, setShowSalary] = useState(rules.salary_ceiling !== null)
  const set = (patch: Partial<Rules>) => onChange({ ...rules, ...patch })
  const criteria = rules.criteria ?? []
  function updateCriterion(index: number, patch: Partial<EligibilityCriterion>) {
    set({ criteria: criteria.map((c, i) => i === index ? { ...c, approved: false, ...patch } : c) })
  }
  function addCriterion() {
    let n = 1
    while (criteria.some(c => c.id === `criterion_${n}`)) n++
    set({ criteria: [...criteria, { id: `criterion_${n}`, label: 'New criterion', source_quote: '',
      assessment: 'review', minimum_years: null, approved: false }] })
  }
  function addStandard(value: string) {
    if (value === 'experience') set({ min_experience_years: 0 })
    if (value === 'shifts') set({ require_rotating_shifts: true })
    if (value === 'weekends') set({ require_weekends: true })
    if (value === 'language') set({ required_language: '' })
    if (value === 'salary') setShowSalary(true)
  }
  return <section className="panel p-6"><h2 className="panel-title">Eligibility rules</h2>
    <p className="muted mb-4">Use only requirements supported by the hiring brief. Unapproved criteria need recruiter review.</p>
    <div className="space-y-4">
      {rules.min_experience_years !== null && <div className="form-grid">
        <div><label className="label">Minimum experience (years)</label><input className="input" type="number" min="0" max="80" step="any"
          value={rules.min_experience_years} onChange={e => set({ min_experience_years: e.target.value === '' ? null : Number(e.target.value) })} /></div>
        <div><label className="label">Fresher eligibility</label><select className="input" value={rules.allow_freshers === null ? '' : String(rules.allow_freshers)}
          onChange={e => set({ allow_freshers: e.target.value === '' ? null : e.target.value === 'true' })}>
          <option value="">Needs review</option><option value="true">Allowed</option><option value="false">Not allowed</option></select></div>
      </div>}
      {rules.require_rotating_shifts && <label className="check-label"><input type="checkbox" checked onChange={() => set({ require_rotating_shifts: false })} />Require rotating shifts</label>}
      {rules.require_weekends && <label className="check-label"><input type="checkbox" checked onChange={() => set({ require_weekends: false })} />Require weekends</label>}
      {rules.required_language !== null && <div><label className="label">Required language</label>
        <input className="input" value={rules.required_language} onChange={e => set({ required_language: e.target.value })} />
        <button type="button" className="text-link" onClick={() => set({ required_language: null })}>Remove language rule</button></div>}
      {(showSalary || rules.salary_ceiling !== null) && <div><label className="label">Confidential salary ceiling</label>
        <input className="input" type="number" min="0" step="any" value={rules.salary_ceiling ?? ''}
          onChange={e => set({ salary_ceiling: e.target.value === '' ? null : Number(e.target.value) })} />
        <button type="button" className="text-link" onClick={() => { setShowSalary(false); set({ salary_ceiling: null }) }}>Remove ceiling</button></div>}
      {rules.banking_min_years !== null && <div className="field-box">
        <p className="label">Legacy banking exception · {rules.banking_min_years} years</p>
        <p className="field-hint">Retained for existing drafts. Replace it with a sourced criterion if applicable.</p>
        <button type="button" className="text-link" onClick={() => set({ banking_min_years: null })}>Remove legacy exception</button>
      </div>}
      {criteria.map((c, i) => <div className="field-box space-y-3" key={c.id}>
        <div><label className="label">Criterion</label><input className="input" value={c.label}
          onChange={e => updateCriterion(i, { label: e.target.value })} /></div>
        <div><label className="label">Supporting excerpt from hiring brief</label><textarea className="input" value={c.source_quote}
          onChange={e => updateCriterion(i, { source_quote: e.target.value })} /></div>
        <div><label className="label">Assessment</label><select className="input" value={c.assessment} onChange={e => {
          const assessment = e.target.value as EligibilityCriterion['assessment']
          updateCriterion(i, { assessment, minimum_years: assessment === 'minimum_years' ? 0 : null })
        }}><option value="review">Needs review</option><option value="confirmation">Yes / no requirement</option>
          <option value="minimum_years">Minimum years</option></select></div>
        {c.assessment === 'minimum_years' && <div><label className="label">Minimum years</label><input className="input" type="number" min="0" max="80" step="any"
          value={c.minimum_years ?? ''} onChange={e => updateCriterion(i, { minimum_years: Number(e.target.value) })} /></div>}
        {c.assessment !== 'review' && <label className="check-label"><input type="checkbox" checked={c.approved}
          onChange={e => updateCriterion(i, { approved: e.target.checked })} />Approve automatic check for this explicit requirement</label>}
        <button type="button" className="text-link" onClick={() => set({ criteria: criteria.filter((_, n) => n !== i) })}>Remove criterion</button>
      </div>)}
      <div className="flex flex-wrap gap-3">
        <button type="button" className="btn-secondary" disabled={criteria.length >= 8} onClick={addCriterion}>Add job-specific criterion</button>
        <select className="input max-w-xs" value="" onChange={e => addStandard(e.target.value)}>
          <option value="">Add applicable standard rule</option>
          {rules.min_experience_years === null && <option value="experience">Minimum experience</option>}
          {!rules.require_rotating_shifts && <option value="shifts">Rotating shifts</option>}
          {!rules.require_weekends && <option value="weekends">Weekends</option>}
          {rules.required_language === null && <option value="language">Required language</option>}
          {!showSalary && rules.salary_ceiling === null && <option value="salary">Salary ceiling</option>}
        </select>
      </div>
      <p className="field-hint">These reusable options are not active until you add them to this project. Role-specific skills belong under Job-specific criterion.</p>
    </div>
  </section>
}

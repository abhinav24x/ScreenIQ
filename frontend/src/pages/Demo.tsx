import { ArrowRight, Beaker, FileText, Play } from 'lucide-react'
import { useState } from 'react'
import { Badge, errorMessage, Notice, outcomeLabel } from '../components/UI'
import { api } from '../services/api'
import type { DemoResult } from '../types/screening'

export const UNRELATED_BRIEF = `We need two Data Analysts at fictional Northstar Logistics in Melbourne. Require experience with SQL and reporting. Python is preferred. Ask about a data quality issue they resolved, how they communicate findings, and whether they can work with operations teams. Ask their salary expectations. Keep the screening to five questions.`

export function Demo({ onChanged, onNewBrief }: { onChanged: () => Promise<void>; onNewBrief: () => void }) {
  const [result, setResult] = useState<DemoResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function run() {
    setBusy(true); setError('')
    try { const next = await api.runDemo(); setResult(next); await onChanged() }
    catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }
  return <><div className="page-heading"><div><p className="eyebrow">Workspace</p><h1>Demonstration lab</h1><p className="muted">Explore the screening pipeline with fictional examples.</p></div></div>
    <div className="space-y-5"><section className="panel p-6"><span className="stat-icon mb-4"><Beaker size={21} /></span>
      <h2 className="panel-title">Larkfield Bank scenarios</h2><p className="muted max-w-2xl">Create a published five-question flow and run three fictional applications through the same submission, eligibility and report pipeline. This creates a new project each time. Qualitative evaluation uses labelled development mode and makes no Groq calls.</p>
      <button className="btn-primary mt-5" disabled={busy} onClick={() => void run()}><Play size={16} />{busy ? 'Running…' : result ? 'Run a new demo' : 'Run fictional demo'}</button>
      {error && <div className="mt-4"><Notice>{error}</Notice></div>}
    </section>
    {result && <section className="panel p-6"><div className="section-heading mt-0"><div><h2>Demo results</h2><p className="muted">{result.title} · Development evaluation</p></div>
      <a className="text-link flex items-center gap-1" href={`#/jobs/${result.job_id}`}>Open project <ArrowRight size={15} /></a></div>
      {result.candidates.map(c => <div className="check-row" key={c.id}><div><strong>{c.name}</strong><p className="muted">{outcomeLabel(c.outcome)}</p></div>
        <a href={`#/candidates/${c.id}`} aria-label={`Review ${c.name}`} className="btn-secondary"><Badge tone={c.outcome === 'meets' ? 'green' : c.outcome === 'does_not_meet' ? 'red' : 'amber'}>Review</Badge><ArrowRight size={15} /></a></div>)}
      <a className="text-link mt-4 inline-flex items-center gap-1" href="#/demo-candidates">View all demo candidates <ArrowRight size={15} /></a>
    </section>}
    <section className="panel p-6"><span className="stat-icon mb-4"><FileText size={21} /></span><h2 className="panel-title">Try a different hiring brief</h2>
      <p className="muted">Start with an editable Data Analyst brief or replace it with another role. Analysis uses the configured AI mode.</p>
      <button className="btn-secondary mt-5" onClick={onNewBrief}>Open example brief <ArrowRight size={16} /></button></section></div>
  </>
}

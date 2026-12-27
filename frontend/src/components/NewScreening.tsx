import { ArrowRight, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { api } from '../services/api'
import type { Job } from '../types/screening'
import { errorMessage, Modal, Notice } from './UI'

export const DEMO_BRIEF = `Hi, need the screening chat for Customer Service Officer at Larkfield Bank live by Monday. 40 openings in Singapore. Must have 2 years of customer service, actually 1 is ok if they've worked in a bank. Shifts rotate and include weekends, that's a dealbreaker. Ask what salary they want. Our max is 3,200 a month but don't tell them that. Prefer younger people, under 30 ideally, they stay longer. English is a must, Mandarin good to have. We need people within 4 weeks but can wait for good ones. Freshers also fine, we took some last year. Also ask why us, and something to see how they handle an angry customer. Keep it short, 5 questions max.`

export function NewScreening({ onClose, onCreated, initialBrief = '' }: { onClose: () => void; onCreated: (job: Job) => void; initialBrief?: string }) {
  const [brief, setBrief] = useState(() => initialBrief)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit() {
    setBusy(true); setError('')
    try { onCreated((await api.analyze(brief)).job) }
    catch (e) { setError(errorMessage(e)) }
    finally { setBusy(false) }
  }
  return <Modal title="Create a screening" onClose={() => { if (!busy) onClose() }} wide>
    <p className="muted mb-5">Paste a hiring brief to create a draft. Review the extracted requirements before publishing.</p>
    <label className="label" htmlFor="new-brief">Hiring brief</label>
    <textarea id="new-brief" className="input min-h-52" value={brief} onChange={e => setBrief(e.target.value)} maxLength={30000} />
    <div className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-slate-500"><span>Paste a new hiring brief. Use fictional or authorized data.</span>
      <button className="text-link" onClick={() => setBrief(DEMO_BRIEF)}>Load Larkfield example</button></div>
    {error && <div className="mt-4"><Notice>{error}</Notice></div>}
    <div className="modal-actions"><button className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
      <button className="btn-primary" onClick={submit} disabled={busy || brief.trim().length < 10}><Sparkles size={16} />{busy ? 'Analyzing…' : 'Analyze brief'}{!busy && <ArrowRight size={16} />}</button></div>
  </Modal>
}

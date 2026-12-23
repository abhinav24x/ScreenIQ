import { Copy, ExternalLink, Link2 } from 'lucide-react'
import { useState } from 'react'
import { Modal, Notice } from './UI'

export function ShareScreening({ jobId, onClose }: { jobId: string; onClose: () => void }) {
  const url = `${window.location.origin}/screen/${jobId}`
  const [copied, setCopied] = useState(false)
  const [fallback, setFallback] = useState(false)
  async function copy() {
    try { await navigator.clipboard.writeText(url); setCopied(true); setFallback(false) }
    catch { setFallback(true) }
  }
  return <Modal title="Share screening" onClose={onClose}>
    <p className="muted mb-5">Share this link with candidates to start the published screening.</p>
    <label className="label" htmlFor="share-url">Candidate link</label><input id="share-url" className="input" readOnly value={url} onFocus={e => e.target.select()} />
    {copied && <div className="mt-3"><Notice success>Link copied.</Notice></div>}
    {fallback && <p className="field-hint mt-3">Copy is unavailable. Select the link and copy it manually.</p>}
    <div className="modal-actions"><a className="btn-secondary" href={url} target="_blank" rel="noreferrer"><ExternalLink size={16} />Open link</a>
      <button className="btn-primary" onClick={() => void copy()}>{copied ? <Link2 size={16} /> : <Copy size={16} />}{copied ? 'Copied' : 'Copy link'}</button></div>
  </Modal>
}

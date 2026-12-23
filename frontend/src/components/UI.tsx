import { AlertCircle, CheckCircle2, LoaderCircle, X } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'green' | 'amber' | 'red' }) {
  return <span className={`badge badge-${tone}`}><span className="badge-dot" />{children}</span>
}

export function Notice({ children, success = false }: { children: ReactNode; success?: boolean }) {
  const Icon = success ? CheckCircle2 : AlertCircle
  return <div role="status" className={`notice ${success ? 'notice-success' : ''}`}><Icon size={18} className="shrink-0" /> <span>{children}</span></div>
}

export function Busy({ label = 'Loading workspace' }: { label?: string }) {
  return <div className="flex items-center gap-2 py-8 text-sm text-slate-500"><LoaderCircle size={18} className="animate-spin" />{label}</div>
}

export function Modal({ title, children, onClose, wide = false }: { title: string; children: ReactNode; onClose: () => void; wide?: boolean }) {
  useEffect(() => {
    const handler = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [onClose])
  return <div className="modal-overlay" onMouseDown={onClose}>
    <section role="dialog" aria-modal="true" aria-label={title} className={`modal-panel ${wide ? 'modal-wide' : ''}`} onMouseDown={e => e.stopPropagation()}>
      <div className="modal-heading"><h2>{title}</h2><button className="icon-button" aria-label="Close dialog" onClick={onClose}><X size={20} /></button></div>
      {children}
    </section>
  </div>
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.'
}

export function outcomeLabel(outcome: string) {
  return ({ meets: 'Meets requirements', does_not_meet: 'Does not meet requirements', needs_review: 'Needs further review', insufficient_information: 'Insufficient information' } as Record<string, string>)[outcome] || outcome
}

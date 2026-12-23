import { ScanLine } from 'lucide-react'

export function Brand() {
  return <div className="flex items-center gap-3">
    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-400 text-emerald-950"><ScanLine size={24} /></span>
    <span className="text-xl font-semibold tracking-tight text-white">ScreenIQ</span>
  </div>
}

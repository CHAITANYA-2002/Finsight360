import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react'
import { createContext, useCallback, useContext, useMemo, useState } from 'react'

type ToastKind = 'success' | 'error' | 'info' | 'warning'
interface Toast {
  id: number
  kind: ToastKind
  title: string
  body?: string
}

interface ToastApi {
  push: (kind: ToastKind, title: string, body?: string) => void
  success: (title: string, body?: string) => void
  error: (title: string, body?: string) => void
  info: (title: string, body?: string) => void
}

const ToastContext = createContext<ToastApi | null>(null)

let seq = 0

const CONFIG: Record<ToastKind, { icon: typeof Info; ring: string; iconClass: string }> = {
  success: { icon: CheckCircle2, ring: 'border-emerald-200 dark:border-emerald-900', iconClass: 'text-emerald-500' },
  error: { icon: XCircle, ring: 'border-rose-200 dark:border-rose-900', iconClass: 'text-rose-500' },
  warning: { icon: AlertTriangle, ring: 'border-amber-200 dark:border-amber-900', iconClass: 'text-amber-500' },
  info: { icon: Info, ring: 'border-brand-200 dark:border-brand-900', iconClass: 'text-brand-500' },
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])

  const remove = useCallback((id: number) => setToasts((t) => t.filter((x) => x.id !== id)), [])

  const push = useCallback(
    (kind: ToastKind, title: string, body?: string) => {
      const id = ++seq
      setToasts((t) => [...t, { id, kind, title, body }])
      setTimeout(() => remove(id), 4500)
    },
    [remove],
  )

  const api = useMemo<ToastApi>(
    () => ({
      push,
      success: (title, body) => push('success', title, body),
      error: (title, body) => push('error', title, body),
      info: (title, body) => push('info', title, body),
    }),
    [push],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-80 flex-col gap-2">
        {toasts.map((t) => {
          const cfg = CONFIG[t.kind]
          const Icon = cfg.icon
          return (
            <div
              key={t.id}
              className={`pointer-events-auto flex animate-toast-in items-start gap-3 rounded-xl border ${cfg.ring} bg-white p-3.5 shadow-pop dark:bg-ink-900`}
            >
              <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${cfg.iconClass}`} />
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold">{t.title}</div>
                {t.body && <div className="mt-0.5 text-xs text-ink-500 dark:text-ink-400">{t.body}</div>}
              </div>
              <button
                onClick={() => remove(t.id)}
                className="rounded-lg p-1 text-ink-400 hover:bg-slate-100 dark:hover:bg-ink-800"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast outside ToastProvider')
  return ctx
}

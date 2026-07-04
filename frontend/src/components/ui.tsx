import clsx from 'clsx'
import { ArrowDownRight, ArrowUpRight, X } from 'lucide-react'
import type { ComponentType, ReactNode } from 'react'

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string
  subtitle?: string
  actions?: ReactNode
}) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-500 dark:text-ink-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = 'default',
  trend,
}: {
  label: string
  value: ReactNode
  hint?: ReactNode
  icon?: ComponentType<{ className?: string }>
  tone?: 'default' | 'positive' | 'negative' | 'warning'
  trend?: { direction: 'up' | 'down'; label: string; good?: boolean }
}) {
  const toneRing = {
    default: 'text-brand-600 bg-brand-50 dark:bg-brand-950/60 dark:text-brand-300',
    positive: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60 dark:text-emerald-300',
    negative: 'text-rose-600 bg-rose-50 dark:bg-rose-950/60 dark:text-rose-300',
    warning: 'text-amber-600 bg-amber-50 dark:bg-amber-950/60 dark:text-amber-300',
  }[tone]
  return (
    <div className="card card-hover p-5">
      <div className="flex items-start justify-between">
        <div className="text-xs font-semibold uppercase tracking-wide text-ink-500 dark:text-ink-400">{label}</div>
        {Icon && (
          <div className={clsx('flex h-9 w-9 items-center justify-center rounded-xl', toneRing)}>
            <Icon className="h-4.5 w-4.5 h-[18px] w-[18px]" />
          </div>
        )}
      </div>
      <div
        className={clsx(
          'mt-2 text-2xl font-bold tnum',
          tone === 'positive' && 'text-emerald-600 dark:text-emerald-400',
          tone === 'negative' && 'text-rose-600 dark:text-rose-400',
          tone === 'warning' && 'text-amber-600 dark:text-amber-400',
        )}
      >
        {value}
      </div>
      <div className="mt-1.5 flex items-center gap-2">
        {trend && (
          <span
            className={clsx(
              'inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-xs font-semibold',
              trend.good
                ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-300'
                : 'bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-300',
            )}
          >
            {trend.direction === 'up' ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
            {trend.label}
          </span>
        )}
        {hint && <div className="text-xs text-ink-500 dark:text-ink-400">{hint}</div>}
      </div>
    </div>
  )
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  wide,
}: {
  open: boolean
  onClose: () => void
  title: string
  subtitle?: string
  children: ReactNode
  wide?: boolean
}) {
  if (!open) return null
  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink-950/60 p-4 pt-[8vh] backdrop-blur-sm animate-fade-in"
      onClick={onClose}
    >
      <div
        className={clsx('card w-full animate-scale-in p-6 shadow-pop', wide ? 'max-w-3xl' : 'max-w-lg')}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-5 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-bold tracking-tight">{title}</h2>
            {subtitle && <p className="mt-0.5 text-sm text-ink-500 dark:text-ink-400">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-ink-400 transition-colors hover:bg-slate-100 hover:text-ink-600 dark:hover:bg-ink-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function EmptyState({
  title,
  body,
  icon: Icon,
  illustration,
  action,
}: {
  title: string
  body: string
  icon?: ComponentType<{ className?: string }>
  illustration?: ComponentType<{ className?: string }>
  action?: ReactNode
}) {
  const Illustration = illustration
  return (
    <div className="card flex flex-col items-center justify-center px-6 py-14 text-center">
      {Illustration ? (
        <Illustration className="mb-5 h-32 w-44" />
      ) : (
        Icon && (
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-ink-400 dark:bg-ink-800">
            <Icon className="h-7 w-7" />
          </div>
        )
      )}
      <div className="text-base font-semibold">{title}</div>
      <p className="mt-1.5 max-w-sm text-sm text-ink-500 dark:text-ink-400">{body}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx('skeleton', className)} />
}

export function CardSkeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="card space-y-3 p-5">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-8 w-2/3" />
      {Array.from({ length: lines - 1 }).map((_, i) => (
        <Skeleton key={i} className="h-3 w-full" />
      ))}
    </div>
  )
}

export function StatGridSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="card space-y-3 p-5">
          <Skeleton className="h-3 w-1/2" />
          <Skeleton className="h-7 w-2/3" />
          <Skeleton className="h-3 w-3/4" />
        </div>
      ))}
    </div>
  )
}

const STATUS_TONES: Record<string, string> = {
  draft: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
  sent: 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300',
  partially_paid: 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300',
  paid: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300',
  overdue: 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300',
  cancelled: 'bg-slate-100 text-slate-400 line-through dark:bg-slate-800',
  active: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300',
  closed: 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400',
  info: 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300',
  warning: 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300',
  critical: 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300',
}

export function StatusBadge({ value }: { value: string }) {
  const isDot = ['active', 'paid', 'overdue', 'sent', 'draft', 'partially_paid', 'cancelled'].includes(value)
  return (
    <span className={clsx('badge capitalize', STATUS_TONES[value] ?? STATUS_TONES.draft)}>
      {isDot && <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />}
      {value.replace(/_/g, ' ')}
    </span>
  )
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
      {message}
    </div>
  )
}

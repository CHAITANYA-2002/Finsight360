import type { TooltipProps } from 'recharts'
import { inr } from '../lib/api'

/** Themed tooltip used across all Recharts charts so dark mode looks right. */
export function ChartTooltip({ active, payload, label, money = true }: TooltipProps<number, string> & { money?: boolean }) {
  if (!active || !payload || payload.length === 0) return null
  return (
    <div className="rounded-xl border border-slate-200 bg-white/95 px-3 py-2 text-xs shadow-pop backdrop-blur dark:border-slate-700 dark:bg-ink-900/95">
      {label != null && <div className="mb-1 font-semibold text-ink-700 dark:text-ink-200">{label}</div>}
      <div className="space-y-0.5">
        {payload.map((entry, i) => (
          <div key={i} className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-sm" style={{ background: entry.color }} />
            <span className="text-ink-500 dark:text-ink-400">{entry.name}</span>
            <span className="ml-auto font-semibold tnum">
              {money ? inr(Math.abs(Number(entry.value))) : Number(entry.value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

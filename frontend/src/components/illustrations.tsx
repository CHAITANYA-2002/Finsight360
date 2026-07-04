// Lightweight branded line-illustrations for empty states, so blank screens
// feel intentional and designed rather than "nothing here".

export function EmptyGoals({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 140" className={className} fill="none" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="100" cy="126" rx="70" ry="8" className="fill-slate-200 dark:fill-slate-800" />
      <circle cx="100" cy="64" r="46" className="stroke-brand-200 dark:stroke-brand-900" strokeWidth="3" />
      <circle cx="100" cy="64" r="30" className="stroke-brand-300 dark:stroke-brand-800" strokeWidth="3" />
      <circle cx="100" cy="64" r="14" className="fill-brand-500" />
      <path d="M100 64 L150 24" className="stroke-brand-600" strokeWidth="4" strokeLinecap="round" />
      <path d="M150 24 l-13 2 l4 -13 z" className="fill-emerald-500" />
    </svg>
  )
}

export function EmptyTransactions({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 140" className={className} fill="none" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="100" cy="126" rx="72" ry="8" className="fill-slate-200 dark:fill-slate-800" />
      <rect x="46" y="30" width="108" height="78" rx="10" className="fill-white stroke-slate-200 dark:fill-slate-900 dark:stroke-slate-700" strokeWidth="3" />
      <rect x="60" y="46" width="46" height="7" rx="3.5" className="fill-slate-200 dark:fill-slate-700" />
      <rect x="60" y="62" width="80" height="6" rx="3" className="fill-slate-100 dark:fill-slate-800" />
      <rect x="60" y="76" width="80" height="6" rx="3" className="fill-slate-100 dark:fill-slate-800" />
      <rect x="60" y="90" width="54" height="6" rx="3" className="fill-slate-100 dark:fill-slate-800" />
      <circle cx="150" cy="96" r="20" className="fill-brand-500" />
      <path d="M150 88 v16 M142 96 h16" stroke="white" strokeWidth="3.5" strokeLinecap="round" />
    </svg>
  )
}

export function EmptyInsights({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 140" className={className} fill="none" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="100" cy="126" rx="66" ry="8" className="fill-slate-200 dark:fill-slate-800" />
      <path d="M100 34 a26 26 0 0 1 14 48 v10 h-28 v-10 a26 26 0 0 1 14 -48z" className="fill-amber-100 stroke-amber-400 dark:fill-amber-950/40" strokeWidth="3" />
      <rect x="88" y="96" width="24" height="8" rx="4" className="fill-slate-300 dark:fill-slate-700" />
      <rect x="90" y="108" width="20" height="6" rx="3" className="fill-slate-200 dark:fill-slate-800" />
      <g className="stroke-amber-400" strokeWidth="3" strokeLinecap="round">
        <path d="M150 40 l10 -6" /><path d="M156 60 l11 0" /><path d="M50 40 l-10 -6" /><path d="M44 60 l-11 0" />
      </g>
    </svg>
  )
}

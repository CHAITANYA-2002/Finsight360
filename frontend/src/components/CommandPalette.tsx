import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  CreditCard,
  FileText,
  LayoutDashboard,
  ReceiptIndianRupee,
  Search,
  Sparkles,
  Target,
  TrendingUp,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import type { SearchResult } from '../lib/types'

const COMMANDS = [
  { label: 'Go to Workspace', to: '/', icon: LayoutDashboard, keywords: 'dashboard home' },
  { label: 'Go to Expenses', to: '/expenses', icon: ReceiptIndianRupee, keywords: 'transactions import budget' },
  { label: 'Go to Invoices', to: '/invoices', icon: FileText, keywords: 'receivables clients billing' },
  { label: 'Go to Loans', to: '/loans', icon: CreditCard, keywords: 'emi debt credit refinance' },
  { label: 'Go to Goals', to: '/goals', icon: Target, keywords: 'savings goal target emergency fund' },
  { label: 'Go to Investments', to: '/investments', icon: TrendingUp, keywords: 'portfolio risk sharpe' },
  { label: 'Go to AI Insights', to: '/insights', icon: Sparkles, keywords: 'recommendations alerts' },
]

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [query, setQuery] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()

  useEffect(() => {
    if (open) {
      setQuery('')
      setTimeout(() => inputRef.current?.focus(), 30)
    }
  }, [open])

  const { data: results = [] } = useQuery({
    queryKey: ['search', query],
    queryFn: async () => (await api.get<SearchResult[]>('/search', { params: { q: query } })).data,
    enabled: open && query.trim().length >= 2,
  })

  if (!open) return null

  const q = query.trim().toLowerCase()
  const commands = COMMANDS.filter(
    (c) => !q || c.label.toLowerCase().includes(q) || c.keywords.includes(q),
  )

  const go = (to: string) => {
    navigate(to)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/50 pt-24 backdrop-blur-sm" onClick={onClose}>
      <div
        className="w-full max-w-xl overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2 border-b border-slate-200 px-4 dark:border-slate-700">
          <Search className="h-4 w-4 text-slate-400" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose()
              if (e.key === 'Enter') {
                const first = results[0]?.url ?? commands[0]?.to
                if (first) go(first)
              }
            }}
            placeholder="Search transactions, invoices, clients, loans…"
            className="w-full bg-transparent py-3.5 text-sm outline-none placeholder:text-slate-400"
          />
        </div>
        <div className="max-h-96 overflow-y-auto p-2">
          {commands.length > 0 && (
            <>
              <div className="px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Navigate
              </div>
              {commands.map(({ label, to, icon: Icon }) => (
                <button
                  key={to}
                  onClick={() => go(to)}
                  className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <Icon className="h-4 w-4 text-slate-400" />
                  {label}
                  <ArrowRight className="ml-auto h-3.5 w-3.5 text-slate-300" />
                </button>
              ))}
            </>
          )}
          {results.length > 0 && (
            <>
              <div className="px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Results
              </div>
              {results.map((r) => (
                <button
                  key={`${r.entity_type}-${r.entity_id}`}
                  onClick={() => go(r.url)}
                  className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <span className="badge bg-slate-100 capitalize text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {r.entity_type}
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{r.title}</span>
                    <span className="block truncate text-xs text-slate-400">{r.subtitle}</span>
                  </span>
                </button>
              ))}
            </>
          )}
          {q.length >= 2 && results.length === 0 && commands.length === 0 && (
            <div className="px-4 py-8 text-center text-sm text-slate-400">No matches for “{query}”.</div>
          )}
        </div>
      </div>
    </div>
  )
}

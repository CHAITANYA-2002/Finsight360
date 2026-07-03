import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { ChartTooltip } from '../components/ChartTooltip'
import { EmptyState, ErrorNote, Modal, PageHeader, StatCard } from '../components/ui'
import { api, apiErrorMessage, inr } from '../lib/api'
import { useToast } from '../lib/toast'
import type { InvestmentOverview, Portfolio, RebalanceSuggestion, RiskMetrics } from '../lib/types'

const PIE_COLORS = ['#3380ff', '#10b981', '#f59e0b', '#8b5cf6', '#f43f5e', '#14b8a6', '#64748b']

export default function InvestmentsPage() {
  const queryClient = useQueryClient()
  const [addOpen, setAddOpen] = useState(false)

  const { data: portfolios = [] } = useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => (await api.get<Portfolio[]>('/investments/portfolios')).data,
  })
  const { data: overview } = useQuery({
    queryKey: ['inv-overview'],
    queryFn: async () => (await api.get<InvestmentOverview>('/investments/overview')).data,
  })
  const { data: risk } = useQuery({
    queryKey: ['inv-risk'],
    queryFn: async () => (await api.get<RiskMetrics>('/investments/risk')).data,
  })
  const { data: rebalance = [] } = useQuery({
    queryKey: ['inv-rebalance'],
    queryFn: async () => (await api.get<RebalanceSuggestion[]>('/investments/rebalance')).data,
  })

  const toast = useToast()
  const removeHolding = useMutation({
    mutationFn: async (id: number) => api.delete(`/investments/holdings/${id}`),
    onSuccess: () => {
      toast.success('Holding removed')
      void queryClient.invalidateQueries()
    },
  })

  const holdings = portfolios.flatMap((p) => p.holdings)
  const pnl = Number(overview?.unrealized_pnl ?? 0)

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Investment Center"
        subtitle="Allocation, diversification, risk metrics, rebalancing."
        actions={
          <button className="btn-primary" onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Add holding
          </button>
        }
      />

      {overview && (
        <div className="mb-4 grid gap-4 sm:grid-cols-4">
          <StatCard label="Current value" value={inr(overview.current_value)} />
          <StatCard label="Unrealized P&L" value={inr(overview.unrealized_pnl)} tone={pnl >= 0 ? 'positive' : 'negative'} hint={`Invested ${inr(overview.invested_value)}`} />
          <StatCard label="Diversification" value={`${overview.diversification_score}/100`} tone={overview.diversification_score < 40 ? 'warning' : 'default'} />
          <StatCard
            label="1-day VaR (95%)"
            value={risk?.var_95_1d_amount ? inr(risk.var_95_1d_amount) : '—'}
            hint={risk?.data_note}
            tone="default"
          />
        </div>
      )}

      {overview?.concentration_flag && (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300">
          ⚠ {overview.concentration_flag}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        {/* holdings table */}
        <div className="card overflow-x-auto lg:col-span-2">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800">
                <th className="px-4 py-2.5">Holding</th>
                <th className="px-4 py-2.5">Class</th>
                <th className="px-4 py-2.5 text-right">Qty</th>
                <th className="px-4 py-2.5 text-right">Avg cost</th>
                <th className="px-4 py-2.5 text-right">Value</th>
                <th className="px-4 py-2.5 text-right">P&L</th>
                <th className="px-4 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {holdings.map((h) => {
                const value = Number(h.quantity) * Number(h.current_price)
                const cost = Number(h.quantity) * Number(h.avg_buy_price)
                const hpnl = value - cost
                return (
                  <tr key={h.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800/60">
                    <td className="px-4 py-2.5">
                      <div className="font-semibold">{h.symbol}</div>
                      <div className="text-xs text-slate-400">{h.name || h.sector}</div>
                    </td>
                    <td className="px-4 py-2.5 capitalize text-slate-500">{h.asset_class.replace('_', ' ')}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{Number(h.quantity)}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{inr(h.avg_buy_price, 2)}</td>
                    <td className="px-4 py-2.5 text-right font-semibold tabular-nums">{inr(value)}</td>
                    <td className={clsx('px-4 py-2.5 text-right tabular-nums', hpnl >= 0 ? 'text-emerald-600' : 'text-rose-600')}>
                      {hpnl >= 0 ? '+' : ''}{inr(hpnl)}
                    </td>
                    <td className="px-2 py-2.5">
                      <button className="rounded p-1.5 text-slate-300 hover:text-rose-500" onClick={() => removeHolding.mutate(h.id)} title="Remove">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          {holdings.length === 0 && (
            <div className="p-10 text-center text-sm text-slate-400">No holdings yet — add your first position to unlock risk analytics.</div>
          )}
        </div>

        {/* allocation + risk */}
        <div className="space-y-4">
          <div className="card p-4">
            <h3 className="mb-2 text-sm font-semibold">Asset allocation</h3>
            {overview && overview.allocation_by_class.length > 0 ? (
              <>
                <div className="h-40">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={overview.allocation_by_class.map((s) => ({ name: s.label, value: Number(s.value) }))} dataKey="value" innerRadius={40} outerRadius={65} paddingAngle={2}>
                        {overview.allocation_by_class.map((_, i) => (
                          <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip content={<ChartTooltip />} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="mt-1 space-y-1">
                  {overview.allocation_by_class.map((s, i) => (
                    <div key={s.label} className="flex items-center gap-2 text-xs">
                      <span className="h-2.5 w-2.5 rounded-sm" style={{ background: PIE_COLORS[i % PIE_COLORS.length] }} />
                      <span className="capitalize">{s.label.replace('_', ' ')}</span>
                      <span className="ml-auto font-semibold tabular-nums">{s.pct}%</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="py-6 text-center text-sm text-slate-400">Nothing to chart yet.</div>
            )}
          </div>

          <div className="card p-4">
            <h3 className="mb-2 text-sm font-semibold">Risk metrics</h3>
            {risk ? (
              <div className="space-y-1.5 text-sm">
                {[
                  ['Annualized volatility', risk.annualized_volatility !== null ? `${(risk.annualized_volatility * 100).toFixed(1)}%` : null],
                  ['Sharpe ratio', risk.sharpe_ratio?.toFixed(2) ?? null],
                  ['Beta vs NIFTY 50', risk.beta?.toFixed(2) ?? null],
                  ['1-day VaR (95%)', risk.var_95_1d_pct !== null ? `${risk.var_95_1d_pct.toFixed(2)}%` : null],
                ].map(([label, value]) => (
                  <div key={label as string} className="flex justify-between">
                    <span className="text-slate-500">{label}</span>
                    <span className="font-semibold tabular-nums">{value ?? '—'}</span>
                  </div>
                ))}
                <p className="pt-1 text-xs text-slate-400">{risk.data_note}</p>
              </div>
            ) : (
              <div className="text-sm text-slate-400">Loading…</div>
            )}
          </div>
        </div>
      </div>

      {/* rebalancing */}
      <div className="mt-4">
        <h3 className="mb-2 text-sm font-semibold">Rebalancing suggestions</h3>
        {rebalance.length === 0 ? (
          <EmptyState title="No suggestions" body="Add holdings to compare your mix against the strategic target allocation." />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {rebalance.map((s) => (
              <div key={s.asset_class} className="card p-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold capitalize">{s.asset_class.replace('_', ' ')}</span>
                  <span
                    className={clsx(
                      'badge capitalize',
                      s.action === 'reduce' && 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300',
                      s.action === 'increase' && 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300',
                      s.action === 'hold' && 'bg-slate-100 text-slate-500 dark:bg-slate-800',
                    )}
                  >
                    {s.action}
                  </span>
                </div>
                <div className="mt-1 text-xs tabular-nums text-slate-400">{s.current_pct}% now → {s.target_pct}% target</div>
                <p className="mt-2 text-xs leading-relaxed text-slate-500">{s.explanation}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      <AddHoldingModal open={addOpen} onClose={() => setAddOpen(false)} portfolios={portfolios} />
    </div>
  )
}

function AddHoldingModal({ open, onClose, portfolios }: { open: boolean; onClose: () => void; portfolios: Portfolio[] }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [form, setForm] = useState({
    portfolio: '', symbol: '', name: '', asset_class: 'equity', sector: '', quantity: '', avg_buy_price: '', current_price: '',
  })
  const [error, setError] = useState<string | null>(null)

  const save = useMutation({
    mutationFn: async () => {
      let portfolioId = form.portfolio
      if (!portfolioId) {
        if (portfolios.length > 0) {
          portfolioId = String(portfolios[0].id)
        } else {
          const { data } = await api.post('/investments/portfolios', { name: 'Core portfolio' })
          portfolioId = String(data.id)
        }
      }
      const { portfolio: _p, ...holding } = form
      return api.post(`/investments/portfolios/${portfolioId}/holdings`, holding)
    },
    onSuccess: () => {
      setError(null)
      toast.success('Holding added', `${form.symbol.toUpperCase()} · diversification & risk updated.`)
      onClose()
      void queryClient.invalidateQueries()
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm((f) => ({ ...f, [k]: e.target.value }))

  return (
    <Modal open={open} onClose={onClose} title="Add holding">
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Symbol</label><input className="input" value={form.symbol} onChange={set('symbol')} placeholder="RELIANCE" /></div>
          <div>
            <label className="label">Asset class</label>
            <select className="input" value={form.asset_class} onChange={set('asset_class')}>
              {['equity', 'mutual_fund', 'etf', 'debt', 'gold', 'cash', 'crypto', 'real_estate'].map((c) => (
                <option key={c} value={c}>{c.replace('_', ' ')}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Name</label><input className="input" value={form.name} onChange={set('name')} /></div>
          <div><label className="label">Sector</label><input className="input" value={form.sector} onChange={set('sector')} placeholder="IT / Energy / Banks" /></div>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div><label className="label">Quantity</label><input className="input" type="number" step="any" value={form.quantity} onChange={set('quantity')} /></div>
          <div><label className="label">Avg buy ₹</label><input className="input" type="number" step="any" value={form.avg_buy_price} onChange={set('avg_buy_price')} /></div>
          <div><label className="label">Current ₹</label><input className="input" type="number" step="any" value={form.current_price} onChange={set('current_price')} /></div>
        </div>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!form.symbol || !form.quantity || save.isPending} onClick={() => save.mutate()}>
          Add holding
        </button>
      </div>
    </Modal>
  )
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Calculator, Plus, RefreshCcw } from 'lucide-react'
import { useState } from 'react'
import { ErrorNote, Modal, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { api, apiErrorMessage, inr, pct } from '../lib/api'
import { useToast } from '../lib/toast'
import type { AmortizationRow, DebtOverview, Loan } from '../lib/types'

export default function LoansPage() {
  const queryClient = useQueryClient()
  const [createOpen, setCreateOpen] = useState(false)
  const [affordOpen, setAffordOpen] = useState(false)
  const [refiLoan, setRefiLoan] = useState<Loan | null>(null)
  const [scheduleLoan, setScheduleLoan] = useState<Loan | null>(null)

  const { data: loans = [] } = useQuery({
    queryKey: ['loans'],
    queryFn: async () => (await api.get<Loan[]>('/loans')).data,
  })
  const { data: overview } = useQuery({
    queryKey: ['debt-overview'],
    queryFn: async () => (await api.get<DebtOverview>('/loans/overview')).data,
  })

  const toast = useToast()
  const close = useMutation({
    mutationFn: async (id: number) => api.post(`/loans/${id}/close`),
    onSuccess: () => {
      toast.success('Loan closed', 'Debt overview & health score updated.')
      void queryClient.invalidateQueries()
    },
  })

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Loan & Credit Center"
        subtitle="EMI planning, FOIR affordability, amortization, refinancing simulation."
        actions={
          <>
            <button className="btn-secondary" onClick={() => setAffordOpen(true)}>
              <Calculator className="h-4 w-4" /> Affordability check
            </button>
            <button className="btn-primary" onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" /> Add loan
            </button>
          </>
        }
      />

      {overview && (
        <div className="mb-4 grid gap-4 sm:grid-cols-4">
          <StatCard label="Total outstanding" value={inr(overview.total_outstanding)} hint={`${overview.loan_count} active loans`} />
          <StatCard label="Monthly EMIs" value={inr(overview.total_emi_monthly)} />
          <StatCard
            label="FOIR"
            value={pct(overview.foir)}
            tone={overview.foir > 0.5 ? 'negative' : overview.foir > 0.35 ? 'warning' : 'positive'}
            hint="EMIs ÷ monthly income (lenders cap ~50%)"
          />
          <StatCard label="Debt health" value={<span className="capitalize">{overview.debt_health}</span>} hint={`Weighted rate ${overview.weighted_avg_rate}%`} tone={overview.debt_health === 'stressed' ? 'negative' : overview.debt_health === 'manageable' ? 'warning' : 'positive'} />
        </div>
      )}

      <div className="card overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800">
              <th className="px-4 py-2.5">Loan</th>
              <th className="px-4 py-2.5">Rate</th>
              <th className="px-4 py-2.5 text-right">EMI</th>
              <th className="px-4 py-2.5 text-right">Outstanding</th>
              <th className="px-4 py-2.5">Progress</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody>
            {loans.map((loan) => {
              const progress = (loan.months_elapsed / loan.tenure_months) * 100
              return (
                <tr key={loan.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800/60">
                  <td className="px-4 py-3">
                    <div className="font-semibold">{loan.name}</div>
                    <div className="text-xs capitalize text-slate-400">{loan.loan_type} · {loan.lender}</div>
                  </td>
                  <td className="px-4 py-3 tabular-nums">{Number(loan.annual_rate)}%</td>
                  <td className="px-4 py-3 text-right font-semibold tabular-nums">{inr(loan.emi)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{inr(loan.outstanding_principal)}</td>
                  <td className="px-4 py-3">
                    <div className="h-1.5 w-28 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                      <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.min(progress, 100)}%` }} />
                    </div>
                    <div className="mt-1 text-[11px] text-slate-400">{loan.months_elapsed}/{loan.tenure_months} months</div>
                  </td>
                  <td className="px-4 py-3"><StatusBadge value={loan.status} /></td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1.5">
                      <button className="btn-secondary !px-2.5 !py-1 text-xs" onClick={() => setScheduleLoan(loan)}>Schedule</button>
                      {loan.status === 'active' && (
                        <>
                          <button className="btn-secondary !px-2.5 !py-1 text-xs" onClick={() => setRefiLoan(loan)}>
                            <RefreshCcw className="h-3 w-3" /> Refinance
                          </button>
                          <button className="btn-secondary !px-2.5 !py-1 text-xs" onClick={() => close.mutate(loan.id)}>Close</button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {loans.length === 0 && <div className="p-10 text-center text-sm text-slate-400">No loans tracked. Add one to see EMI, FOIR, and refinancing options.</div>}
      </div>

      <NewLoanModal open={createOpen} onClose={() => setCreateOpen(false)} />
      <AffordabilityModal open={affordOpen} onClose={() => setAffordOpen(false)} />
      {refiLoan && <RefinanceModal loan={refiLoan} onClose={() => setRefiLoan(null)} />}
      {scheduleLoan && <ScheduleModal loan={scheduleLoan} onClose={() => setScheduleLoan(null)} />}
    </div>
  )
}

function NewLoanModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [form, setForm] = useState({
    name: '', loan_type: 'personal', lender: '', principal: '', annual_rate: '', tenure_months: '', start_date: new Date().toISOString().slice(0, 10),
  })
  const [error, setError] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: async () => api.post('/loans', { ...form, tenure_months: Number(form.tenure_months) }),
    onSuccess: () => {
      setError(null)
      toast.success('Loan added', 'FOIR & debt health recalculated.')
      onClose()
      void queryClient.invalidateQueries()
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm((f) => ({ ...f, [k]: e.target.value }))
  return (
    <Modal open={open} onClose={onClose} title="Add loan">
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Name</label><input className="input" value={form.name} onChange={set('name')} placeholder="Home loan" /></div>
          <div>
            <label className="label">Type</label>
            <select className="input" value={form.loan_type} onChange={set('loan_type')}>
              {['home', 'car', 'personal', 'education', 'business', 'gold', 'other'].map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
        </div>
        <div><label className="label">Lender</label><input className="input" value={form.lender} onChange={set('lender')} placeholder="HDFC Bank" /></div>
        <div className="grid grid-cols-3 gap-3">
          <div><label className="label">Principal ₹</label><input className="input" type="number" value={form.principal} onChange={set('principal')} /></div>
          <div><label className="label">Rate % p.a.</label><input className="input" type="number" step="0.01" value={form.annual_rate} onChange={set('annual_rate')} /></div>
          <div><label className="label">Tenure (months)</label><input className="input" type="number" value={form.tenure_months} onChange={set('tenure_months')} /></div>
        </div>
        <div><label className="label">Start date</label><input className="input" type="date" value={form.start_date} onChange={set('start_date')} /></div>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!form.name || !form.principal || !form.tenure_months || save.isPending} onClick={() => save.mutate()}>
          Add loan
        </button>
      </div>
    </Modal>
  )
}

interface AffordResult {
  emi: string
  foir: number
  existing_emi_total: string
  verdict: string
  explanation: string
  max_affordable_emi: string
}

function AffordabilityModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState({ monthly_income: '', principal: '', annual_rate: '9', tenure_months: '60' })
  const [result, setResult] = useState<AffordResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const run = useMutation({
    mutationFn: async () =>
      (await api.post<AffordResult>('/loans/affordability', { ...form, tenure_months: Number(form.tenure_months) })).data,
    onSuccess: (data) => { setError(null); setResult(data) },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }))
  const tone = result?.verdict === 'comfortable' ? 'text-emerald-600' : result?.verdict === 'stretched' ? 'text-amber-600' : 'text-rose-600'
  return (
    <Modal open={open} onClose={() => { setResult(null); onClose() }} title="Can I afford this loan?">
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Monthly income ₹</label><input className="input" type="number" value={form.monthly_income} onChange={set('monthly_income')} /></div>
          <div><label className="label">Loan amount ₹</label><input className="input" type="number" value={form.principal} onChange={set('principal')} /></div>
          <div><label className="label">Rate % p.a.</label><input className="input" type="number" step="0.01" value={form.annual_rate} onChange={set('annual_rate')} /></div>
          <div><label className="label">Tenure (months)</label><input className="input" type="number" value={form.tenure_months} onChange={set('tenure_months')} /></div>
        </div>
        <button className="btn-primary w-full" disabled={!form.monthly_income || !form.principal || run.isPending} onClick={() => run.mutate()}>
          Evaluate
        </button>
        <ErrorNote message={error} />
        {result && (
          <div className="space-y-2 rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <div className={`text-lg font-bold capitalize ${tone}`}>{result.verdict}</div>
            <div className="grid grid-cols-3 gap-2 text-sm">
              <div><div className="text-xs text-slate-400">New EMI</div><b className="tabular-nums">{inr(result.emi)}</b></div>
              <div><div className="text-xs text-slate-400">FOIR</div><b className="tabular-nums">{pct(result.foir)}</b></div>
              <div><div className="text-xs text-slate-400">Max safe EMI</div><b className="tabular-nums">{inr(result.max_affordable_emi)}</b></div>
            </div>
            <p className="text-sm text-slate-500">{result.explanation}</p>
          </div>
        )}
      </div>
    </Modal>
  )
}

interface RefiResult {
  current_emi: string
  new_emi: string
  monthly_saving: string
  total_interest_current: string
  total_interest_new: string
  net_saving_after_fee: string
  break_even_months: number | null
  worthwhile: boolean
  explanation: string
}

function RefinanceModal({ loan, onClose }: { loan: Loan; onClose: () => void }) {
  const [form, setForm] = useState({ new_annual_rate: '', processing_fee: '0' })
  const [result, setResult] = useState<RefiResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const run = useMutation({
    mutationFn: async () =>
      (await api.post<RefiResult>('/loans/refinance', { loan_id: loan.id, ...form })).data,
    onSuccess: (data) => { setError(null); setResult(data) },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  return (
    <Modal open onClose={onClose} title={`Refinance — ${loan.name}`}>
      <div className="space-y-3">
        <p className="text-sm text-slate-500">
          Current: {Number(loan.annual_rate)}% · EMI {inr(loan.emi)} · outstanding {inr(loan.outstanding_principal)}
        </p>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">New rate % p.a.</label><input className="input" type="number" step="0.01" value={form.new_annual_rate} onChange={(e) => setForm((f) => ({ ...f, new_annual_rate: e.target.value }))} /></div>
          <div><label className="label">Processing fee ₹</label><input className="input" type="number" value={form.processing_fee} onChange={(e) => setForm((f) => ({ ...f, processing_fee: e.target.value }))} /></div>
        </div>
        <button className="btn-primary w-full" disabled={!form.new_annual_rate || run.isPending} onClick={() => run.mutate()}>
          Simulate
        </button>
        <ErrorNote message={error} />
        {result && (
          <div className="space-y-2 rounded-lg border border-slate-200 p-4 text-sm dark:border-slate-800">
            <div className={`font-bold ${result.worthwhile ? 'text-emerald-600' : 'text-rose-600'}`}>
              {result.worthwhile ? `Worth it — saves ${inr(result.net_saving_after_fee)} net` : 'Not worth it at these terms'}
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div><div className="text-xs text-slate-400">EMI</div><b className="tabular-nums">{inr(result.current_emi)} → {inr(result.new_emi)}</b></div>
              <div><div className="text-xs text-slate-400">Monthly saving</div><b className="tabular-nums">{inr(result.monthly_saving)}</b></div>
              <div><div className="text-xs text-slate-400">Break-even</div><b>{result.break_even_months ? `${result.break_even_months} mo` : '—'}</b></div>
            </div>
            <p className="text-slate-500">{result.explanation}</p>
          </div>
        )}
      </div>
    </Modal>
  )
}

function ScheduleModal({ loan, onClose }: { loan: Loan; onClose: () => void }) {
  const { data: schedule = [] } = useQuery({
    queryKey: ['schedule', loan.id],
    queryFn: async () => (await api.get<AmortizationRow[]>(`/loans/${loan.id}/schedule`)).data,
  })
  return (
    <Modal open onClose={onClose} title={`Amortization — ${loan.name}`} wide>
      <div className="max-h-[60vh] overflow-y-auto">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-white dark:bg-slate-900">
            <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-400 dark:border-slate-800">
              <th className="py-2 pr-4">#</th>
              <th className="py-2 pr-4">Date</th>
              <th className="py-2 pr-4 text-right">EMI</th>
              <th className="py-2 pr-4 text-right">Principal</th>
              <th className="py-2 pr-4 text-right">Interest</th>
              <th className="py-2 text-right">Outstanding</th>
            </tr>
          </thead>
          <tbody>
            {schedule.map((row) => (
              <tr key={row.month} className={`border-b border-slate-100 last:border-0 dark:border-slate-800/60 ${row.month <= loan.months_elapsed ? 'opacity-50' : ''}`}>
                <td className="py-1.5 pr-4 tabular-nums">{row.month}</td>
                <td className="py-1.5 pr-4 text-slate-500">{row.payment_date}</td>
                <td className="py-1.5 pr-4 text-right tabular-nums">{inr(row.emi, 2)}</td>
                <td className="py-1.5 pr-4 text-right tabular-nums">{inr(row.principal_component, 2)}</td>
                <td className="py-1.5 pr-4 text-right tabular-nums text-slate-500">{inr(row.interest_component, 2)}</td>
                <td className="py-1.5 text-right tabular-nums">{inr(row.outstanding, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Modal>
  )
}

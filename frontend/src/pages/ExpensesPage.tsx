import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { AlertTriangle, Download, Pencil, Plus, Repeat, Trash2, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { EmptyState, ErrorNote, Modal, PageHeader, StatCard } from '../components/ui'
import { EmptyTransactions } from '../components/illustrations'
import { api, apiErrorMessage, inr, tokenStore } from '../lib/api'
import { categoryMeta } from '../lib/categoryMeta'
import { useToast } from '../lib/toast'
import {
  CATEGORIES,
  prettyCategory,
  type BudgetStatus,
  type ForecastPoint,
  type RecurringGroup,
  type Transaction,
} from '../lib/types'

type Tab = 'transactions' | 'budgets' | 'recurring' | 'anomalies'

interface Anomaly {
  transaction_id: number
  date: string
  merchant: string
  category: string
  amount: number
  typical_amount: number
  z_score: number
}

export default function ExpensesPage() {
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<Tab>('transactions')
  const [importOpen, setImportOpen] = useState(false)
  const [filter, setFilter] = useState({ category: '', search: '', txn_type: '' })
  const [addOpen, setAddOpen] = useState(false)
  const [editTxn, setEditTxn] = useState<Transaction | null>(null)

  const { data: txns } = useQuery({
    queryKey: ['transactions', filter],
    queryFn: async () =>
      (
        await api.get<{ total: number; items: Transaction[] }>('/transactions', {
          params: {
            category: filter.category || undefined,
            search: filter.search || undefined,
            txn_type: filter.txn_type || undefined,
            limit: 100,
          },
        })
      ).data,
  })
  const { data: budgets = [] } = useQuery({
    queryKey: ['budgets'],
    queryFn: async () => (await api.get<BudgetStatus[]>('/budgets')).data,
  })
  const { data: recurring = [] } = useQuery({
    queryKey: ['recurring'],
    queryFn: async () => (await api.get<RecurringGroup[]>('/transactions/recurring')).data,
  })
  const { data: anomalies = [] } = useQuery({
    queryKey: ['anomalies'],
    queryFn: async () => (await api.get<Anomaly[]>('/transactions/anomalies')).data,
  })
  const { data: forecast = [] } = useQuery({
    queryKey: ['forecast'],
    queryFn: async () => (await api.get<ForecastPoint[]>('/transactions/forecast')).data,
  })

  const toast = useToast()
  const recategorize = useMutation({
    mutationFn: async ({ id, category }: { id: number; category: string }) =>
      api.patch(`/transactions/${id}`, { category }),
    onSuccess: () => {
      toast.success('Category updated')
      void queryClient.invalidateQueries({ queryKey: ['transactions'] })
    },
  })
  const remove = useMutation({
    mutationFn: async (id: number) => api.delete(`/transactions/${id}`),
    onSuccess: () => {
      toast.success('Transaction deleted')
      void queryClient.invalidateQueries()
    },
  })

  const exportCsv = () => {
    const params = new URLSearchParams()
    if (filter.category) params.set('category', filter.category)
    if (filter.txn_type) params.set('txn_type', filter.txn_type)
    // fetch with auth then trigger a download (endpoint requires the bearer token)
    fetch(`/api/v1/transactions/export?${params}`, {
      headers: { Authorization: `Bearer ${tokenStore.access}` },
    })
      .then((r) => r.blob())
      .then((blob) => {
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = 'finsight-transactions.csv'
        a.click()
        URL.revokeObjectURL(url)
        toast.success('Export ready', 'finsight-transactions.csv downloaded')
      })
      .catch(() => toast.error('Export failed'))
  }

  const monthlySubs = recurring
    .filter((r) => r.is_subscription)
    .reduce((sum, r) => sum + (Number(r.avg_amount) * 30) / Math.max(r.interval_days, 1), 0)

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Expense Intelligence"
        subtitle="Add your own, import a bank CSV — then budgets, subscriptions, and anomalies."
        actions={
          <>
            <button className="btn-secondary" onClick={exportCsv} title="Export to CSV">
              <Download className="h-4 w-4" /> Export
            </button>
            <button className="btn-secondary" onClick={() => setImportOpen(true)}>
              <Upload className="h-4 w-4" /> Import
            </button>
            <button className="btn-primary" onClick={() => setAddOpen(true)}>
              <Plus className="h-4 w-4" /> Add transaction
            </button>
          </>
        }
      />

      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        <StatCard label="Transactions" value={txns?.total ?? '—'} />
        <StatCard label="Committed to subscriptions" value={inr(monthlySubs)} hint={`${recurring.filter((r) => r.is_subscription).length} recurring merchants`} />
        <StatCard
          label="Next-month forecast"
          value={forecast[0] ? inr(forecast[0].projected_net) : '—'}
          tone={forecast[0] && Number(forecast[0].projected_net) < 0 ? 'negative' : 'positive'}
          hint={forecast[0] ? `80% band ${inr(forecast[0].lower)} … ${inr(forecast[0].upper)}` : 'Needs 4+ months of history'}
        />
      </div>

      <div className="mb-4 flex gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
        {(
          [
            ['transactions', 'Transactions'],
            ['budgets', 'Budgets'],
            ['recurring', 'Recurring'],
            ['anomalies', `Anomalies${anomalies.length ? ` (${anomalies.length})` : ''}`],
          ] as [Tab, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={clsx(
              'flex-1 rounded-md py-1.5 text-sm font-medium transition-colors',
              tab === key ? 'bg-white shadow-sm dark:bg-slate-700' : 'text-slate-500',
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'transactions' && (
        <div className="card overflow-hidden">
          <div className="flex flex-wrap gap-2 border-b border-slate-200 p-3 dark:border-slate-800">
            <input
              className="input max-w-xs"
              placeholder="Search description or merchant…"
              value={filter.search}
              onChange={(e) => setFilter((f) => ({ ...f, search: e.target.value }))}
            />
            <select className="input max-w-[180px]" value={filter.category} onChange={(e) => setFilter((f) => ({ ...f, category: e.target.value }))}>
              <option value="">All categories</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{prettyCategory(c)}</option>
              ))}
            </select>
            <select className="input max-w-[130px]" value={filter.txn_type} onChange={(e) => setFilter((f) => ({ ...f, txn_type: e.target.value }))}>
              <option value="">All types</option>
              <option value="debit">Debit</option>
              <option value="credit">Credit</option>
            </select>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800">
                  <th className="px-4 py-2.5">Date</th>
                  <th className="px-4 py-2.5">Merchant / description</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5 text-right">Amount</th>
                  <th className="px-4 py-2.5" />
                </tr>
              </thead>
              <tbody>
                {(txns?.items ?? []).map((t) => (
                  <tr key={t.id} className="group border-b border-slate-100 last:border-0 hover:bg-slate-50 dark:border-slate-800/60 dark:hover:bg-slate-800/40">
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-500">{t.txn_date}</td>
                    <td className="max-w-md px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <span
                          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-base"
                          style={{ backgroundColor: `${categoryMeta(t.category).color}1a` }}
                          aria-hidden
                        >
                          {categoryMeta(t.category).glyph}
                        </span>
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 font-medium">
                            <span className="truncate">{t.merchant}</span>
                            {t.is_recurring && <Repeat className="h-3 w-3 shrink-0 text-brand-400" aria-label="recurring" />}
                          </div>
                          <div className="truncate text-xs text-slate-400">{t.description}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <select
                        className="rounded-md border-0 bg-slate-100 px-2 py-1 text-xs font-medium dark:bg-slate-800"
                        value={t.category}
                        onChange={(e) => recategorize.mutate({ id: t.id, category: e.target.value })}
                        title={`source: ${t.category_source}`}
                      >
                        {CATEGORIES.map((c) => (
                          <option key={c} value={c}>{prettyCategory(c)}</option>
                        ))}
                      </select>
                    </td>
                    <td className={clsx('whitespace-nowrap px-4 py-2.5 text-right font-semibold tabular-nums', t.txn_type === 'credit' ? 'text-emerald-600' : '')}>
                      {t.txn_type === 'credit' ? '+' : '−'}{inr(t.amount, 2)}
                    </td>
                    <td className="whitespace-nowrap px-2 py-2.5">
                      <div className="flex justify-end gap-1 opacity-0 transition-opacity group-hover:opacity-100">
                        <button onClick={() => setEditTxn(t)} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-200 hover:text-brand-600 dark:hover:bg-slate-700" title="Edit">
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button onClick={() => { if (confirm('Delete this transaction?')) remove.mutate(t.id) }} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-200 hover:text-rose-600 dark:hover:bg-slate-700" title="Delete">
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {txns && txns.items.length === 0 && (
              <div className="flex flex-col items-center px-6 py-12 text-center">
                <EmptyTransactions className="mb-4 h-28 w-40" />
                <div className="text-sm font-semibold">No transactions yet</div>
                <p className="mt-1 max-w-xs text-sm text-slate-400">
                  Click <b>Add transaction</b> to log one by hand, or <b>Import</b> a bank CSV.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'budgets' && <BudgetsTab budgets={budgets} />}

      {tab === 'recurring' && (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800">
                <th className="px-4 py-2.5">Merchant</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5">Cadence</th>
                <th className="px-4 py-2.5">Seen</th>
                <th className="px-4 py-2.5 text-right">Avg amount</th>
              </tr>
            </thead>
            <tbody>
              {recurring.map((r) => (
                <tr key={`${r.merchant}-${r.category}`} className="border-b border-slate-100 last:border-0 dark:border-slate-800/60">
                  <td className="px-4 py-2.5 font-medium">
                    {r.merchant}
                    {r.is_subscription && <span className="badge ml-2 bg-purple-100 text-purple-700 dark:bg-purple-950 dark:text-purple-300">subscription</span>}
                  </td>
                  <td className="px-4 py-2.5 text-slate-500">{prettyCategory(r.category)}</td>
                  <td className="px-4 py-2.5 text-slate-500">every ~{Math.round(r.interval_days)}d</td>
                  <td className="px-4 py-2.5 text-slate-500">{r.occurrences}×, last {r.last_date}</td>
                  <td className="px-4 py-2.5 text-right font-semibold tabular-nums">{inr(r.avg_amount, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {recurring.length === 0 && (
            <div className="p-8 text-center text-sm text-slate-400">
              No recurring patterns yet — detection needs 3+ occurrences of a merchant at a stable cadence.
            </div>
          )}
        </div>
      )}

      {tab === 'anomalies' && (
        <div className="space-y-3">
          {anomalies.length === 0 && (
            <EmptyState title="No anomalies detected" body="The detector flags debits above 3.5 robust z-scores from that category's typical amount." />
          )}
          {anomalies.map((a) => (
            <div key={a.transaction_id} className="card flex items-center gap-4 p-4">
              <AlertTriangle className="h-5 w-5 shrink-0 text-amber-500" />
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold">
                  {inr(a.amount)} at {a.merchant} <span className="font-normal text-slate-400">({a.date})</span>
                </div>
                <div className="text-xs text-slate-500">
                  Typical {prettyCategory(a.category)} spend is {inr(a.typical_amount)} — this is {a.z_score}σ above normal.
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <ImportModal open={importOpen} onClose={() => setImportOpen(false)} />
      <TransactionModal open={addOpen} onClose={() => setAddOpen(false)} />
      {editTxn && <TransactionModal open onClose={() => setEditTxn(null)} existing={editTxn} />}
    </div>
  )
}

function TransactionModal({ open, onClose, existing }: { open: boolean; onClose: () => void; existing?: Transaction }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const isEdit = Boolean(existing)
  const [form, setForm] = useState({
    txn_date: existing?.txn_date ?? new Date().toISOString().slice(0, 10),
    description: existing?.description ?? '',
    merchant: existing?.merchant ?? '',
    amount: existing ? String(existing.amount) : '',
    txn_type: existing?.txn_type ?? 'debit',
    category: existing?.category ?? '',
  })
  const [error, setError] = useState<string | null>(null)
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }))

  const save = useMutation({
    mutationFn: async () => {
      const payload: Record<string, unknown> = {
        txn_date: form.txn_date,
        description: form.description,
        amount: form.amount,
        txn_type: form.txn_type,
        merchant: form.merchant || undefined,
        category: form.category || undefined,
      }
      return isEdit
        ? api.put(`/transactions/${existing!.id}`, payload)
        : api.post('/transactions', payload)
    },
    onSuccess: () => {
      toast.success(isEdit ? 'Transaction updated' : 'Transaction added',
        isEdit ? undefined : 'Categorized and health score refreshed.')
      setError(null)
      onClose()
      void queryClient.invalidateQueries()
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })

  return (
    <Modal open={open} onClose={onClose} title={isEdit ? 'Edit transaction' : 'Add transaction'}
      subtitle={isEdit ? undefined : 'Log an expense or income by hand.'}>
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Type</label>
            <select className="input" value={form.txn_type} onChange={set('txn_type')}>
              <option value="debit">Expense (debit)</option>
              <option value="credit">Income (credit)</option>
            </select>
          </div>
          <div>
            <label className="label">Amount (₹)</label>
            <input className="input" type="number" min="0.01" step="0.01" value={form.amount} onChange={set('amount')} autoFocus={!isEdit} />
          </div>
        </div>
        <div>
          <label className="label">Description</label>
          <input className="input" value={form.description} onChange={set('description')} placeholder="Lunch with team / Client payment" />
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div>
            <label className="label">Date</label>
            <input className="input" type="date" value={form.txn_date} onChange={set('txn_date')} />
          </div>
          <div>
            <label className="label">Merchant</label>
            <input className="input" value={form.merchant} onChange={set('merchant')} placeholder="auto" />
          </div>
          <div>
            <label className="label">Category</label>
            <select className="input" value={form.category} onChange={set('category')}>
              <option value="">Auto-detect</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{prettyCategory(c)}</option>
              ))}
            </select>
          </div>
        </div>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!form.description || !form.amount || save.isPending} onClick={() => save.mutate()}>
          {isEdit ? 'Save changes' : 'Add transaction'}
        </button>
      </div>
    </Modal>
  )
}

function BudgetsTab({ budgets }: { budgets: BudgetStatus[] }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [form, setForm] = useState({ category: 'food_dining', monthly_limit: '' })
  const [error, setError] = useState<string | null>(null)

  const upsert = useMutation({
    mutationFn: async () => api.put('/budgets', form),
    onSuccess: () => {
      setError(null)
      setForm((f) => ({ ...f, monthly_limit: '' }))
      toast.success('Budget saved', `${prettyCategory(form.category)} · ${inr(form.monthly_limit)}/mo`)
      void queryClient.invalidateQueries({ queryKey: ['budgets'] })
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })

  return (
    <div className="space-y-4">
      <div className="card flex flex-wrap items-end gap-3 p-4">
        <div>
          <label className="label">Category</label>
          <select className="input" value={form.category} onChange={(e) => setForm((f) => ({ ...f, category: e.target.value }))}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{prettyCategory(c)}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">Monthly limit (₹)</label>
          <input className="input" type="number" min="1" value={form.monthly_limit} onChange={(e) => setForm((f) => ({ ...f, monthly_limit: e.target.value }))} />
        </div>
        <button className="btn-primary" disabled={!form.monthly_limit || upsert.isPending} onClick={() => upsert.mutate()}>
          Set budget
        </button>
        <ErrorNote message={error} />
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {budgets.map((b) => (
          <div key={b.id} className="card p-4">
            <div className="flex items-center justify-between text-sm">
              <span className="font-semibold">{prettyCategory(b.category)}</span>
              <span className={clsx('badge', b.on_track ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300' : 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300')}>
                {b.on_track ? 'on track' : 'over pace'}
              </span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
              <div
                className={clsx('h-full rounded-full transition-all', b.utilization_pct >= 100 ? 'bg-rose-500' : b.utilization_pct >= 75 ? 'bg-amber-500' : 'bg-emerald-500')}
                style={{ width: `${Math.min(b.utilization_pct, 100)}%` }}
              />
            </div>
            <div className="mt-1.5 flex justify-between text-xs text-slate-500">
              <span>{inr(b.spent)} spent · {b.utilization_pct}%</span>
              <span>{inr(b.monthly_limit)} limit</span>
            </div>
          </div>
        ))}
        {budgets.length === 0 && (
          <EmptyState title="No budgets yet" body="Budgets turn raw history into a plan — set limits for your top categories above." />
        )}
      </div>
    </div>
  )
}

function ImportModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const fileRef = useRef<HTMLInputElement>(null)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<{ imported_count: number; duplicate_count: number; error_count: number; bank_format: string } | null>(null)

  const upload = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return (await api.post('/transactions/import', form)).data
    },
    onSuccess: (data) => {
      setError(null)
      setResult(data)
      toast.success(`${data.imported_count} transactions imported`, 'Health score & insights refreshed.')
      void queryClient.invalidateQueries()
    },
    onError: (e) => {
      setResult(null)
      setError(apiErrorMessage(e))
    },
  })

  return (
    <Modal open={open} onClose={() => { setResult(null); setError(null); onClose() }} title="Import bank statement">
      <div className="space-y-4">
        <p className="text-sm text-slate-500">
          Supported: <b>HDFC, ICICI, SBI, Axis</b> CSV exports, or a generic
          <code className="mx-1 rounded bg-slate-100 px-1 dark:bg-slate-800">Date, Description, Amount, Type</code> file.
          Duplicate files and overlapping rows are detected automatically.
        </p>
        <input
          ref={fileRef}
          type="file"
          accept=".csv,text/csv"
          className="block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-brand-600 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-brand-700"
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) upload.mutate(file)
          }}
        />
        {upload.isPending && <div className="text-sm text-slate-500">Importing, categorizing, refreshing health score…</div>}
        <ErrorNote message={error} />
        {result && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300">
            Detected <b>{result.bank_format.toUpperCase()}</b> format — {result.imported_count} imported,{' '}
            {result.duplicate_count} duplicates skipped{result.error_count > 0 && `, ${result.error_count} unparseable`}.
            Categorization, recurring detection, insights, and your health score are refreshed.
          </div>
        )}
      </div>
    </Modal>
  )
}

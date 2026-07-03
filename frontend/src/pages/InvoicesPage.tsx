import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Mail, Plus, Send, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { ErrorNote, Modal, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { api, apiErrorMessage, inr } from '../lib/api'
import { useToast } from '../lib/toast'
import type { Client, Invoice, ReceivablesSummary } from '../lib/types'

export default function InvoicesPage() {
  const queryClient = useQueryClient()
  const [createOpen, setCreateOpen] = useState(false)
  const [clientOpen, setClientOpen] = useState(false)
  const [selected, setSelected] = useState<Invoice | null>(null)

  const { data: invoices = [] } = useQuery({
    queryKey: ['invoices'],
    queryFn: async () => (await api.get<Invoice[]>('/invoices')).data,
  })
  const { data: clients = [] } = useQuery({
    queryKey: ['clients'],
    queryFn: async () => (await api.get<Client[]>('/clients')).data,
  })
  const { data: receivables } = useQuery({
    queryKey: ['receivables'],
    queryFn: async () => (await api.get<ReceivablesSummary>('/invoices/receivables')).data,
  })

  const clientName = (id: number) => clients.find((c) => c.id === id)?.name ?? `#${id}`
  const refresh = () => void queryClient.invalidateQueries()

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Invoices & Receivables"
        subtitle="Lifecycle-enforced invoicing — paid invoices are immutable, every action audited."
        actions={
          <>
            <button className="btn-secondary" onClick={() => setClientOpen(true)}>
              <UserPlus className="h-4 w-4" /> New client
            </button>
            <button className="btn-primary" onClick={() => setCreateOpen(true)} disabled={clients.length === 0} title={clients.length === 0 ? 'Add a client first' : ''}>
              <Plus className="h-4 w-4" /> New invoice
            </button>
          </>
        }
      />

      {receivables && (
        <div className="mb-4 grid gap-4 sm:grid-cols-4">
          <StatCard label="Outstanding" value={inr(receivables.total_outstanding)} />
          <StatCard label="Overdue" value={inr(receivables.total_overdue)} tone={Number(receivables.total_overdue) > 0 ? 'negative' : 'positive'} hint={`${receivables.overdue_count} invoices`} />
          <StatCard label="Collected this month" value={inr(receivables.paid_this_month)} tone="positive" />
          <div className="card p-4">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Aging</div>
            <div className="mt-2 space-y-1">
              {Object.entries(receivables.aging).map(([bucket, amount]) => (
                <div key={bucket} className="flex justify-between text-xs">
                  <span className="text-slate-500">{bucket} days</span>
                  <span className="font-semibold tabular-nums">{inr(amount)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="card overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800">
              <th className="px-4 py-2.5">Invoice</th>
              <th className="px-4 py-2.5">Client</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5">Due</th>
              <th className="px-4 py-2.5 text-right">Total</th>
              <th className="px-4 py-2.5 text-right">Balance</th>
            </tr>
          </thead>
          <tbody>
            {invoices.map((inv) => (
              <tr
                key={inv.id}
                onClick={() => setSelected(inv)}
                className="cursor-pointer border-b border-slate-100 last:border-0 hover:bg-slate-50 dark:border-slate-800/60 dark:hover:bg-slate-800/40"
              >
                <td className="px-4 py-3 font-semibold">{inv.invoice_number}</td>
                <td className="px-4 py-3">{clientName(inv.client_id)}</td>
                <td className="px-4 py-3"><StatusBadge value={inv.status} /></td>
                <td className="px-4 py-3 text-slate-500">{inv.due_date}</td>
                <td className="px-4 py-3 text-right font-semibold tabular-nums">{inr(inv.total, 2)}</td>
                <td className="px-4 py-3 text-right tabular-nums text-slate-500">
                  {inr(Number(inv.total) - Number(inv.amount_paid), 2)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {invoices.length === 0 && (
          <div className="flex flex-col items-center gap-2 p-10 text-center">
            <FileText className="h-8 w-8 text-slate-300" />
            <div className="text-sm text-slate-400">No invoices yet. Add a client, then raise your first invoice.</div>
          </div>
        )}
      </div>

      <NewClientModal open={clientOpen} onClose={() => setClientOpen(false)} onSaved={refresh} />
      <NewInvoiceModal open={createOpen} onClose={() => setCreateOpen(false)} clients={clients} onSaved={refresh} />
      {selected && (
        <InvoiceDetailModal
          invoice={invoices.find((i) => i.id === selected.id) ?? selected}
          clientName={clientName(selected.client_id)}
          onClose={() => setSelected(null)}
          onChanged={refresh}
        />
      )}
    </div>
  )
}

function NewClientModal({ open, onClose, onSaved }: { open: boolean; onClose: () => void; onSaved: () => void }) {
  const toast = useToast()
  const [form, setForm] = useState({ name: '', email: '', phone: '', gstin: '', address: '' })
  const [error, setError] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: async () => api.post('/clients', form),
    onSuccess: () => {
      toast.success('Client added', form.name)
      onSaved()
      onClose()
      setForm({ name: '', email: '', phone: '', gstin: '', address: '' })
      setError(null)
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }))
  return (
    <Modal open={open} onClose={onClose} title="New client">
      <div className="space-y-3">
        <div><label className="label">Name *</label><input className="input" value={form.name} onChange={set('name')} /></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Email</label><input className="input" value={form.email} onChange={set('email')} /></div>
          <div><label className="label">Phone</label><input className="input" value={form.phone} onChange={set('phone')} /></div>
        </div>
        <div><label className="label">GSTIN</label><input className="input" value={form.gstin} onChange={set('gstin')} placeholder="29ABCDE1234F1Z5" /></div>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!form.name || save.isPending} onClick={() => save.mutate()}>
          Save client
        </button>
      </div>
    </Modal>
  )
}

interface ItemDraft {
  description: string
  quantity: string
  unit_price: string
  tax_rate: string
}

function NewInvoiceModal({ open, onClose, clients, onSaved }: { open: boolean; onClose: () => void; clients: Client[]; onSaved: () => void }) {
  const toast = useToast()
  const today = new Date().toISOString().slice(0, 10)
  const in30 = new Date(Date.now() + 30 * 86400_000).toISOString().slice(0, 10)
  const [clientId, setClientId] = useState('')
  const [issueDate, setIssueDate] = useState(today)
  const [dueDate, setDueDate] = useState(in30)
  const [items, setItems] = useState<ItemDraft[]>([{ description: '', quantity: '1', unit_price: '', tax_rate: '18' }])
  const [error, setError] = useState<string | null>(null)

  const subtotal = items.reduce((s, it) => s + Number(it.quantity || 0) * Number(it.unit_price || 0), 0)
  const tax = items.reduce((s, it) => s + Number(it.quantity || 0) * Number(it.unit_price || 0) * Number(it.tax_rate || 0) / 100, 0)

  const save = useMutation({
    mutationFn: async () =>
      api.post('/invoices', {
        client_id: Number(clientId),
        issue_date: issueDate,
        due_date: dueDate,
        items: items.filter((it) => it.description && it.unit_price),
      }),
    onSuccess: () => {
      toast.success('Invoice created', 'Saved as draft — send it when ready.')
      onSaved()
      onClose()
      setItems([{ description: '', quantity: '1', unit_price: '', tax_rate: '18' }])
      setError(null)
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })

  const setItem = (idx: number, key: keyof ItemDraft, value: string) =>
    setItems((list) => list.map((it, i) => (i === idx ? { ...it, [key]: value } : it)))

  return (
    <Modal open={open} onClose={onClose} title="New invoice" wide>
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="label">Client</label>
            <select className="input" value={clientId} onChange={(e) => setClientId(e.target.value)}>
              <option value="">Select…</option>
              {clients.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>
          <div><label className="label">Issue date</label><input type="date" className="input" value={issueDate} onChange={(e) => setIssueDate(e.target.value)} /></div>
          <div><label className="label">Due date</label><input type="date" className="input" value={dueDate} onChange={(e) => setDueDate(e.target.value)} /></div>
        </div>

        <div>
          <label className="label">Line items</label>
          <div className="space-y-2">
            {items.map((it, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2">
                <input className="input col-span-6" placeholder="Description" value={it.description} onChange={(e) => setItem(idx, 'description', e.target.value)} />
                <input className="input col-span-2" type="number" min="0.001" placeholder="Qty" value={it.quantity} onChange={(e) => setItem(idx, 'quantity', e.target.value)} />
                <input className="input col-span-2" type="number" min="0" placeholder="Rate ₹" value={it.unit_price} onChange={(e) => setItem(idx, 'unit_price', e.target.value)} />
                <input className="input col-span-2" type="number" min="0" max="100" placeholder="GST %" value={it.tax_rate} onChange={(e) => setItem(idx, 'tax_rate', e.target.value)} />
              </div>
            ))}
          </div>
          <button
            className="mt-2 text-xs font-medium text-brand-600 hover:underline"
            onClick={() => setItems((l) => [...l, { description: '', quantity: '1', unit_price: '', tax_rate: '18' }])}
          >
            + Add line
          </button>
        </div>

        <div className="flex justify-end gap-6 rounded-lg bg-slate-50 px-4 py-2.5 text-sm dark:bg-slate-800/60">
          <span>Subtotal <b className="tabular-nums">{inr(subtotal, 2)}</b></span>
          <span>GST <b className="tabular-nums">{inr(tax, 2)}</b></span>
          <span>Total <b className="tabular-nums">{inr(subtotal + tax, 2)}</b></span>
        </div>

        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!clientId || subtotal <= 0 || save.isPending} onClick={() => save.mutate()}>
          Create draft invoice
        </button>
      </div>
    </Modal>
  )
}

function InvoiceDetailModal({
  invoice,
  clientName,
  onClose,
  onChanged,
}: {
  invoice: Invoice
  clientName: string
  onClose: () => void
  onChanged: () => void
}) {
  const [payment, setPayment] = useState({ amount: '', paid_at: new Date().toISOString().slice(0, 10), method: 'bank_transfer' })
  const [error, setError] = useState<string | null>(null)
  const [reminder, setReminder] = useState<{ subject: string; body: string } | null>(null)
  const balance = Number(invoice.total) - Number(invoice.amount_paid)

  const toast = useToast()
  const act = useMutation({
    mutationFn: async (action: 'send' | 'cancel') => api.post(`/invoices/${invoice.id}/${action}`),
    onSuccess: (_d, action) => {
      setError(null)
      toast.success(action === 'send' ? `${invoice.invoice_number} sent` : `${invoice.invoice_number} cancelled`)
      onChanged()
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  const pay = useMutation({
    mutationFn: async () => api.post(`/invoices/${invoice.id}/payments`, payment),
    onSuccess: () => {
      setError(null)
      toast.success('Payment recorded', 'Cashflow, health score & receivables updated.')
      setPayment((p) => ({ ...p, amount: '' }))
      onChanged()
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })
  const fetchReminder = useMutation({
    mutationFn: async () => (await api.get(`/invoices/${invoice.id}/reminder`, { params: { tone: 'polite' } })).data,
    onSuccess: (data) => { setError(null); setReminder(data) },
    onError: (e) => setError(apiErrorMessage(e)),
  })

  return (
    <Modal open onClose={onClose} title={`${invoice.invoice_number} — ${clientName}`} wide>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge value={invoice.status} />
          <span className="text-sm text-slate-500">Issued {invoice.issue_date} · Due {invoice.due_date}</span>
          <div className="ml-auto flex gap-2">
            {invoice.status === 'draft' && (
              <>
                <button className="btn-primary" onClick={() => act.mutate('send')}><Send className="h-4 w-4" /> Send</button>
                <button className="btn-secondary" onClick={() => act.mutate('cancel')}>Cancel invoice</button>
              </>
            )}
            {['sent', 'partially_paid', 'overdue'].includes(invoice.status) && (
              <button className="btn-secondary" onClick={() => fetchReminder.mutate()}><Mail className="h-4 w-4" /> Reminder email</button>
            )}
          </div>
        </div>

        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-400 dark:border-slate-800">
              <th className="py-2">Description</th>
              <th className="py-2 text-right">Qty</th>
              <th className="py-2 text-right">Rate</th>
              <th className="py-2 text-right">GST</th>
              <th className="py-2 text-right">Amount</th>
            </tr>
          </thead>
          <tbody>
            {invoice.items.map((it) => (
              <tr key={it.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800/60">
                <td className="py-2">{it.description}</td>
                <td className="py-2 text-right tabular-nums">{Number(it.quantity)}</td>
                <td className="py-2 text-right tabular-nums">{inr(it.unit_price, 2)}</td>
                <td className="py-2 text-right tabular-nums">{Number(it.tax_rate)}%</td>
                <td className="py-2 text-right font-medium tabular-nums">{inr(it.line_total, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="flex justify-end gap-6 text-sm">
          <span>Subtotal <b className="tabular-nums">{inr(invoice.subtotal, 2)}</b></span>
          <span>GST <b className="tabular-nums">{inr(invoice.tax_amount, 2)}</b></span>
          <span>Total <b className="tabular-nums">{inr(invoice.total, 2)}</b></span>
          <span>Paid <b className="tabular-nums text-emerald-600">{inr(invoice.amount_paid, 2)}</b></span>
          <span>Balance <b className="tabular-nums">{inr(balance, 2)}</b></span>
        </div>

        {['sent', 'partially_paid', 'overdue'].includes(invoice.status) && (
          <div className="flex flex-wrap items-end gap-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div>
              <label className="label">Record payment (₹)</label>
              <input className="input" type="number" min="1" max={balance} value={payment.amount} onChange={(e) => setPayment((p) => ({ ...p, amount: e.target.value }))} />
            </div>
            <div>
              <label className="label">Date</label>
              <input className="input" type="date" value={payment.paid_at} onChange={(e) => setPayment((p) => ({ ...p, paid_at: e.target.value }))} />
            </div>
            <div>
              <label className="label">Method</label>
              <select className="input" value={payment.method} onChange={(e) => setPayment((p) => ({ ...p, method: e.target.value }))}>
                <option value="bank_transfer">Bank transfer</option>
                <option value="upi">UPI</option>
                <option value="cheque">Cheque</option>
                <option value="cash">Cash</option>
              </select>
            </div>
            <button className="btn-primary" disabled={!payment.amount || pay.isPending} onClick={() => pay.mutate()}>
              Record
            </button>
          </div>
        )}

        {reminder && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm dark:border-slate-800 dark:bg-slate-800/50">
            <div className="font-semibold">{reminder.subject}</div>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-xs text-slate-600 dark:text-slate-300">{reminder.body}</pre>
          </div>
        )}

        <ErrorNote message={error} />
        {invoice.status === 'paid' && (
          <p className="text-xs text-slate-400">This invoice is fully paid and now immutable — edits and cancellation are blocked by the platform.</p>
        )}
      </div>
    </Modal>
  )
}

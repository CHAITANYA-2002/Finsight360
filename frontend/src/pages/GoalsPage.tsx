import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { Plane, PiggyBank, Plus, Target, Trash2, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorNote, Modal, PageHeader, StatCard } from '../components/ui'
import { EmptyGoals } from '../components/illustrations'
import { api, apiErrorMessage, inr } from '../lib/api'
import { useToast } from '../lib/toast'
import { GOAL_CATEGORIES, type SavingsGoal } from '../lib/types'

const CATEGORY_ICON: Record<string, typeof Target> = {
  emergency: PiggyBank,
  travel: Plane,
  investment: TrendingUp,
}

export default function GoalsPage() {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [createOpen, setCreateOpen] = useState(false)
  const [contribGoal, setContribGoal] = useState<SavingsGoal | null>(null)

  const { data: goals = [], isLoading } = useQuery({
    queryKey: ['goals'],
    queryFn: async () => (await api.get<SavingsGoal[]>('/goals')).data,
  })

  const remove = useMutation({
    mutationFn: async (id: number) => api.delete(`/goals/${id}`),
    onSuccess: () => {
      toast.success('Goal deleted')
      void queryClient.invalidateQueries({ queryKey: ['goals'] })
    },
  })

  const totalTarget = goals.reduce((s, g) => s + Number(g.target_amount), 0)
  const totalSaved = goals.reduce((s, g) => s + Number(g.saved_amount), 0)
  const achieved = goals.filter((g) => g.status === 'achieved').length

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        title="Savings Goals"
        subtitle="Set a target, track every contribution, stay on pace."
        actions={
          <button className="btn-primary" onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" /> New goal
          </button>
        }
      />

      {goals.length > 0 && (
        <div className="mb-5 grid gap-4 sm:grid-cols-3">
          <StatCard label="Total saved" value={inr(totalSaved)} icon={PiggyBank} tone="positive"
            hint={`of ${inr(totalTarget)} across ${goals.length} goals`} />
          <StatCard label="Overall progress" value={`${totalTarget > 0 ? Math.round((totalSaved / totalTarget) * 100) : 0}%`} icon={Target} />
          <StatCard label="Achieved" value={achieved} icon={TrendingUp} tone={achieved > 0 ? 'positive' : 'default'} />
        </div>
      )}

      {isLoading ? (
        <div className="text-sm text-ink-400">Loading goals…</div>
      ) : goals.length === 0 ? (
        <EmptyState
          illustration={EmptyGoals}
          title="No savings goals yet"
          body="Whether it's a six-month emergency fund or a trip to Goa, a goal turns 'I should save' into a plan you can track."
          action={<button className="btn-primary" onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> Create your first goal</button>}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {goals.map((g) => {
            const Icon = CATEGORY_ICON[g.category] ?? Target
            const done = g.status === 'achieved'
            return (
              <div key={g.id} className="card card-hover p-5">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className={clsx('flex h-10 w-10 items-center justify-center rounded-xl',
                      done ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-300'
                           : 'bg-brand-50 text-brand-600 dark:bg-brand-950/60 dark:text-brand-300')}>
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="font-semibold">{g.name}</div>
                      <div className="text-xs capitalize text-ink-400">
                        {g.category}{g.target_date ? ` · by ${g.target_date}` : ''}
                      </div>
                    </div>
                  </div>
                  <button onClick={() => remove.mutate(g.id)} className="rounded-lg p-1.5 text-ink-300 hover:text-rose-500" title="Delete goal">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>

                <div className="mt-4 flex items-end justify-between">
                  <div className="text-2xl font-bold tnum">{inr(g.saved_amount)}</div>
                  <div className="text-sm text-ink-400">of {inr(g.target_amount)}</div>
                </div>
                <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    className={clsx('h-full rounded-full transition-all',
                      done ? 'bg-emerald-500' : g.on_track ? 'bg-brand-500' : 'bg-amber-500')}
                    style={{ width: `${Math.min(g.progress_pct, 100)}%` }}
                  />
                </div>
                <div className="mt-1.5 flex items-center justify-between text-xs">
                  <span className="font-semibold tnum">{g.progress_pct}%</span>
                  <span className={clsx(done ? 'text-emerald-600' : g.on_track ? 'text-ink-400' : 'text-amber-600')}>
                    {g.pace_note}
                  </span>
                </div>

                {!done && (
                  <button className="btn-secondary mt-4 w-full" onClick={() => setContribGoal(g)}>
                    <Plus className="h-4 w-4" /> Add contribution
                  </button>
                )}
              </div>
            )
          })}
        </div>
      )}

      <NewGoalModal open={createOpen} onClose={() => setCreateOpen(false)} />
      {contribGoal && <ContributionModal goal={contribGoal} onClose={() => setContribGoal(null)} />}
    </div>
  )
}

function NewGoalModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [form, setForm] = useState({ name: '', category: 'emergency', target_amount: '', target_date: '' })
  const [error, setError] = useState<string | null>(null)

  const save = useMutation({
    mutationFn: async () =>
      api.post('/goals', {
        name: form.name,
        category: form.category,
        target_amount: form.target_amount,
        target_date: form.target_date || null,
      }),
    onSuccess: () => {
      toast.success('Goal created', form.name)
      setForm({ name: '', category: 'emergency', target_amount: '', target_date: '' })
      setError(null)
      onClose()
      void queryClient.invalidateQueries({ queryKey: ['goals'] })
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })

  return (
    <Modal open={open} onClose={onClose} title="New savings goal" subtitle="What are you saving for?">
      <div className="space-y-3">
        <div>
          <label className="label">Goal name</label>
          <input className="input" value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} placeholder="Emergency fund" />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Category</label>
            <select className="input" value={form.category} onChange={(e) => setForm((f) => ({ ...f, category: e.target.value }))}>
              {GOAL_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Target amount (₹)</label>
            <input className="input" type="number" min="1" value={form.target_amount} onChange={(e) => setForm((f) => ({ ...f, target_amount: e.target.value }))} />
          </div>
        </div>
        <div>
          <label className="label">Target date (optional)</label>
          <input className="input" type="date" value={form.target_date} onChange={(e) => setForm((f) => ({ ...f, target_date: e.target.value }))} />
          <p className="mt-1 text-xs text-ink-400">Add a date to get a monthly-savings target and pace tracking.</p>
        </div>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!form.name || !form.target_amount || save.isPending} onClick={() => save.mutate()}>
          Create goal
        </button>
      </div>
    </Modal>
  )
}

function ContributionModal({ goal, onClose }: { goal: SavingsGoal; onClose: () => void }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [form, setForm] = useState({ amount: '', note: '', contributed_on: new Date().toISOString().slice(0, 10) })
  const [error, setError] = useState<string | null>(null)

  const save = useMutation({
    mutationFn: async () => api.post(`/goals/${goal.id}/contributions`, form),
    onSuccess: (res) => {
      const updated = res.data as SavingsGoal
      if (updated.status === 'achieved') toast.success(`🎉 ${goal.name} achieved!`, 'Congratulations — target reached.')
      else toast.success('Contribution added', `${goal.name} · ${updated.progress_pct}% there`)
      onClose()
      void queryClient.invalidateQueries({ queryKey: ['goals'] })
    },
    onError: (e) => setError(apiErrorMessage(e)),
  })

  const remaining = Number(goal.remaining)

  return (
    <Modal open onClose={onClose} title={`Add to '${goal.name}'`} subtitle={`${inr(goal.saved_amount)} saved · ${inr(remaining)} to go`}>
      <div className="space-y-3">
        <div>
          <label className="label">Amount (₹)</label>
          <input className="input" type="number" min="1" value={form.amount} onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))} autoFocus />
          {goal.monthly_needed && (
            <button className="mt-1.5 text-xs font-medium text-brand-600 hover:underline"
              onClick={() => setForm((f) => ({ ...f, amount: String(Math.round(Number(goal.monthly_needed))) }))}>
              Use suggested monthly amount ({inr(goal.monthly_needed)})
            </button>
          )}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Date</label>
            <input className="input" type="date" value={form.contributed_on} onChange={(e) => setForm((f) => ({ ...f, contributed_on: e.target.value }))} />
          </div>
          <div>
            <label className="label">Note (optional)</label>
            <input className="input" value={form.note} onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))} placeholder="Salary saving" />
          </div>
        </div>
        <ErrorNote message={error} />
        <button className="btn-primary w-full" disabled={!form.amount || save.isPending} onClick={() => save.mutate()}>
          Add contribution
        </button>
      </div>
    </Modal>
  )
}

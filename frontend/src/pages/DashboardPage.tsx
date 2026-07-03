import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  Activity,
  CalendarClock,
  Landmark,
  ReceiptIndianRupee,
  Sparkles,
  Target,
  TrendingDown,
  TrendingUp,
  Wallet,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartTooltip } from '../components/ChartTooltip'
import { CardSkeleton, PageHeader, StatCard, StatGridSkeleton, StatusBadge } from '../components/ui'
import { api, inr } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Dashboard, HealthOut, Insight, SavingsGoal } from '../lib/types'

function HealthRing({ score, grade }: { score: number; grade: string }) {
  const radius = 52
  const circumference = 2 * Math.PI * radius
  const filled = (score / 100) * circumference
  const tone = score >= 75 ? '#10b981' : score >= 55 ? '#f59e0b' : '#f43f5e'
  return (
    <div className="relative h-36 w-36">
      <svg viewBox="0 0 120 120" className="h-full w-full -rotate-90">
        <circle cx="60" cy="60" r={radius} fill="none" strokeWidth="10" className="stroke-slate-200 dark:stroke-slate-800" />
        <circle
          cx="60" cy="60" r={radius} fill="none" strokeWidth="10" strokeLinecap="round"
          strokeDasharray={`${filled} ${circumference - filled}`}
          stroke={tone}
          className="transition-all duration-700"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="text-4xl font-extrabold tnum">{Math.round(score)}</div>
        <div className="text-xs font-semibold text-ink-500">Grade {grade}</div>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { user } = useAuth()
  const { data: dash, isLoading } = useQuery({
    queryKey: ['dashboard'],
    queryFn: async () => (await api.get<Dashboard>('/dashboard')).data,
  })
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: async () => (await api.get<HealthOut>('/health-score')).data,
  })
  const { data: insights = [] } = useQuery({
    queryKey: ['insights'],
    queryFn: async () => (await api.get<Insight[]>('/insights')).data,
  })
  const { data: goals = [] } = useQuery({
    queryKey: ['goals'],
    queryFn: async () => (await api.get<SavingsGoal[]>('/goals')).data,
  })

  if (isLoading || !dash) {
    return (
      <div className="mx-auto max-w-6xl space-y-4">
        <PageHeader title="Workspace" subtitle="Loading your financial picture…" />
        <StatGridSkeleton />
        <div className="grid gap-4 lg:grid-cols-3">
          <CardSkeleton lines={5} />
          <CardSkeleton lines={5} />
          <CardSkeleton lines={5} />
        </div>
      </div>
    )
  }

  const chartData = dash.cashflow_last_6m.map((p) => ({
    month: p.month.slice(5),
    Inflow: Number(p.inflow),
    Outflow: -Number(p.outflow),
  }))
  const savingsRate =
    Number(dash.month_inflow) > 0
      ? (Number(dash.month_inflow) - Number(dash.month_outflow)) / Number(dash.month_inflow)
      : 0

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(' ')[0] ?? ''}`}
        subtitle="Your financial workspace — everything important, one screen."
      />

      <div className="grid gap-4 lg:grid-cols-4">
        {/* health */}
        <div className="card lg:row-span-2 flex flex-col items-center justify-center gap-3 p-6">
          <div className="text-xs font-semibold uppercase tracking-wide text-ink-500">Financial Health</div>
          {health ? (
            <>
              <HealthRing score={health.score} grade={health.grade} />
              <div className="mt-1 w-full space-y-2">
                {Object.entries(health.components)
                  .sort(([, a], [, b]) => a.score - b.score)
                  .slice(0, 3)
                  .map(([name, c]) => (
                    <div key={name}>
                      <div className="flex items-center justify-between text-xs">
                        <span className="capitalize text-ink-500">{name.replace(/_/g, ' ')}</span>
                        <span className="font-semibold tnum text-ink-600 dark:text-ink-300">{Math.round(c.score)}</span>
                      </div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                        <div
                          className={clsx('h-full rounded-full', c.score >= 70 ? 'bg-emerald-500' : c.score >= 45 ? 'bg-amber-500' : 'bg-rose-500')}
                          style={{ width: `${c.score}%` }}
                        />
                      </div>
                    </div>
                  ))}
              </div>
              <Link to="/insights" className="mt-1 text-xs font-semibold text-brand-600 hover:underline">
                See what to improve →
              </Link>
            </>
          ) : (
            <div className="text-sm text-ink-400">Computing…</div>
          )}
        </div>

        <StatCard label="Net worth" value={inr(dash.net_worth)} icon={Wallet}
          hint={`Investments ${inr(dash.net_worth_breakdown.investments ?? 0)}`} />
        <StatCard label="This month inflow" value={inr(dash.month_inflow)} icon={TrendingUp} tone="positive"
          trend={savingsRate > 0 ? { direction: 'up', label: `${Math.round(savingsRate * 100)}% saved`, good: true } : undefined} />
        <StatCard label="This month outflow" value={inr(dash.month_outflow)} icon={TrendingDown} />

        {/* cashflow chart */}
        <div className="card p-5 lg:col-span-3">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Cashflow — last 6 months</h3>
            <Link to="/expenses" className="text-xs font-semibold text-brand-600 hover:underline">Expense analytics →</Link>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} stackOffset="sign" margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" className="stroke-slate-200 dark:stroke-slate-800" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(v: number) => `${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11 }} axisLine={false} tickLine={false} width={44} />
                <Tooltip cursor={{ fill: 'rgb(148 163 184 / 0.1)' }} content={<ChartTooltip />} />
                <Bar dataKey="Inflow" fill="#10b981" radius={[4, 4, 0, 0]} stackId="flow" />
                <Bar dataKey="Outflow" fill="#f43f5e" radius={[0, 0, 4, 4]} stackId="flow" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        {/* upcoming */}
        <div className="card p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <CalendarClock className="h-4 w-4 text-ink-400" /> Upcoming 30 days
          </h3>
          <div className="space-y-2.5">
            {dash.upcoming.length === 0 && <div className="text-sm text-ink-400">Nothing due — clear runway.</div>}
            {dash.upcoming.slice(0, 6).map((u, i) => (
              <div key={i} className="flex items-center justify-between text-sm">
                <div className="min-w-0">
                  <div className="truncate font-medium">{u.label}</div>
                  <div className="text-xs text-ink-400">{u.due_date}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={u.kind === 'invoice_due' ? 'sent' : u.kind === 'emi' ? 'warning' : 'info'} />
                  <span className="font-semibold tnum">{inr(u.amount)}</span>
                </div>
              </div>
            ))}
            {dash.upcoming.length > 6 && (
              <div className="pt-1 text-xs text-ink-400">+{dash.upcoming.length - 6} more this month</div>
            )}
          </div>
        </div>

        {/* insights */}
        <div className="card p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <Sparkles className="h-4 w-4 text-brand-500" /> AI insights
            {dash.active_insights > 0 && (
              <span className="badge bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300">{dash.active_insights}</span>
            )}
          </h3>
          <div className="space-y-2.5">
            {insights.slice(0, 4).map((ins) => (
              <Link key={ins.id} to="/insights" className="block rounded-xl border border-slate-200 p-2.5 transition-colors hover:border-brand-300 dark:border-slate-800">
                <div className="flex items-start gap-2">
                  <StatusBadge value={ins.severity} />
                  <div className="min-w-0 text-sm font-medium leading-snug">{ins.title}</div>
                </div>
              </Link>
            ))}
            {insights.length === 0 && <div className="text-sm text-ink-400">No active insights. Import data to feed the engine.</div>}
          </div>
        </div>

        {/* activity */}
        <div className="card p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <Activity className="h-4 w-4 text-ink-400" /> Recent activity
          </h3>
          <div className="space-y-2.5">
            {dash.recent_activity.slice(0, 7).map((a) => (
              <div key={a.id} className="flex items-baseline justify-between gap-2 text-xs">
                <span className="truncate font-medium capitalize text-ink-600 dark:text-ink-300">
                  {a.action.replace(/[._]/g, ' ')}
                </span>
                <span className="shrink-0 text-ink-400">{new Date(a.created_at).toLocaleDateString('en-IN')}</span>
              </div>
            ))}
            {dash.recent_activity.length === 0 && <div className="text-sm text-ink-400">No activity yet.</div>}
          </div>
        </div>
      </div>

      {/* savings goals */}
      {goals.length > 0 && (
        <div className="card mt-4 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold">
              <Target className="h-4 w-4 text-brand-500" /> Savings goals
            </h3>
            <Link to="/goals" className="text-xs font-semibold text-brand-600 hover:underline">Manage goals →</Link>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {goals.slice(0, 3).map((g) => (
              <Link key={g.id} to="/goals" className="rounded-xl border border-slate-200 p-3 transition-colors hover:border-brand-300 dark:border-slate-800">
                <div className="flex items-center justify-between text-sm">
                  <span className="truncate font-medium">{g.name}</span>
                  <span className="tnum text-xs font-semibold">{g.progress_pct}%</span>
                </div>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    className={clsx('h-full rounded-full', g.status === 'achieved' ? 'bg-emerald-500' : g.on_track ? 'bg-brand-500' : 'bg-amber-500')}
                    style={{ width: `${Math.min(g.progress_pct, 100)}%` }}
                  />
                </div>
                <div className="mt-1.5 text-xs text-ink-400">{inr(g.saved_amount)} of {inr(g.target_amount)}</div>
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* receivables strip */}
      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        <StatCard label="Receivables outstanding" value={inr(dash.receivables_outstanding)} icon={ReceiptIndianRupee} />
        <StatCard label="Overdue" value={inr(dash.receivables_overdue)} icon={CalendarClock}
          tone={Number(dash.receivables_overdue) > 0 ? 'negative' : 'positive'} />
        <StatCard label="Total debt" value={inr(dash.total_debt)} icon={Landmark}
          hint={dash.budget_alerts > 0 ? `${dash.budget_alerts} budget alert(s)` : 'All budgets on track'} />
      </div>
    </div>
  )
}

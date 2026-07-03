import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import { ArrowDownRight, ArrowUpRight, CalendarClock, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { PageHeader, StatCard, StatusBadge } from '../components/ui'
import { api, inr } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Dashboard, HealthOut, Insight } from '../lib/types'

function HealthRing({ score, grade }: { score: number; grade: string }) {
  const radius = 52
  const circumference = 2 * Math.PI * radius
  const filled = (score / 100) * circumference
  const tone = score >= 75 ? 'stroke-emerald-500' : score >= 55 ? 'stroke-amber-500' : 'stroke-rose-500'
  return (
    <div className="relative h-36 w-36">
      <svg viewBox="0 0 120 120" className="h-full w-full -rotate-90">
        <circle cx="60" cy="60" r={radius} fill="none" strokeWidth="10" className="stroke-slate-200 dark:stroke-slate-800" />
        <circle
          cx="60" cy="60" r={radius} fill="none" strokeWidth="10" strokeLinecap="round"
          strokeDasharray={`${filled} ${circumference - filled}`}
          className={clsx('transition-all duration-700', tone)}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="text-3xl font-extrabold tabular-nums">{Math.round(score)}</div>
        <div className="text-xs font-semibold text-slate-500">Grade {grade}</div>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { user } = useAuth()
  const { data: dash } = useQuery({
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

  if (!dash) {
    return <div className="flex h-64 items-center justify-center text-sm text-slate-400">Loading workspace…</div>
  }

  const chartData = dash.cashflow_last_6m.map((p) => ({
    month: p.month.slice(5),
    Inflow: Number(p.inflow),
    Outflow: -Number(p.outflow),
    net: Number(p.net),
  }))

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(' ')[0] ?? ''}`}
        subtitle="Your financial workspace — everything important, one screen."
      />

      <div className="grid gap-4 lg:grid-cols-4">
        {/* health */}
        <div className="card flex flex-col items-center justify-center gap-2 p-5 lg:row-span-2">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Financial Health</div>
          {health ? (
            <>
              <HealthRing score={health.score} grade={health.grade} />
              <div className="mt-1 w-full space-y-1.5">
                {Object.entries(health.components)
                  .sort(([, a], [, b]) => a.score - b.score)
                  .slice(0, 3)
                  .map(([name, c]) => (
                    <div key={name} className="flex items-center justify-between text-xs">
                      <span className="capitalize text-slate-500">{name.replace(/_/g, ' ')}</span>
                      <span className={clsx('font-semibold tabular-nums', c.score < 50 ? 'text-rose-500' : 'text-slate-600 dark:text-slate-300')}>
                        {Math.round(c.score)}
                      </span>
                    </div>
                  ))}
              </div>
              <Link to="/insights" className="mt-1 text-xs font-medium text-brand-600 hover:underline">
                See what to improve →
              </Link>
            </>
          ) : (
            <div className="text-sm text-slate-400">Computing…</div>
          )}
        </div>

        <StatCard label="Net worth" value={inr(dash.net_worth)} hint={`Investments ${inr(dash.net_worth_breakdown.investments ?? 0)} · Debt ${inr(dash.total_debt)}`} />
        <StatCard
          label="This month inflow"
          value={<span className="flex items-center gap-1"><ArrowUpRight className="h-5 w-5 text-emerald-500" />{inr(dash.month_inflow)}</span>}
        />
        <StatCard
          label="This month outflow"
          value={<span className="flex items-center gap-1"><ArrowDownRight className="h-5 w-5 text-rose-500" />{inr(dash.month_outflow)}</span>}
        />

        {/* cashflow chart */}
        <div className="card p-5 lg:col-span-3">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Cashflow — last 6 months</h3>
            <Link to="/expenses" className="text-xs font-medium text-brand-600 hover:underline">Expense analytics →</Link>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} stackOffset="sign" margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" className="stroke-slate-200 dark:stroke-slate-800" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(v: number) => `${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11 }} axisLine={false} tickLine={false} width={44} />
                <Tooltip formatter={(v) => inr(Math.abs(Number(v)))} contentStyle={{ borderRadius: 12, fontSize: 12 }} />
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
            <CalendarClock className="h-4 w-4 text-slate-400" /> Upcoming 30 days
          </h3>
          <div className="space-y-2.5">
            {dash.upcoming.length === 0 && <div className="text-sm text-slate-400">Nothing due — clear runway.</div>}
            {dash.upcoming.map((u, i) => (
              <div key={i} className="flex items-center justify-between text-sm">
                <div className="min-w-0">
                  <div className="truncate font-medium">{u.label}</div>
                  <div className="text-xs text-slate-400">{u.due_date}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={u.kind === 'invoice_due' ? 'sent' : u.kind === 'emi' ? 'warning' : 'info'} />
                  <span className="font-semibold tabular-nums">{inr(u.amount)}</span>
                </div>
              </div>
            ))}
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
              <Link key={ins.id} to="/insights" className="block rounded-lg border border-slate-200 p-2.5 hover:border-brand-300 dark:border-slate-800">
                <div className="flex items-start gap-2">
                  <StatusBadge value={ins.severity} />
                  <div className="min-w-0 text-sm font-medium leading-snug">{ins.title}</div>
                </div>
              </Link>
            ))}
            {insights.length === 0 && <div className="text-sm text-slate-400">No active insights. Import data to feed the engine.</div>}
          </div>
        </div>

        {/* activity */}
        <div className="card p-5">
          <h3 className="mb-3 text-sm font-semibold">Recent activity</h3>
          <div className="space-y-2">
            {dash.recent_activity.slice(0, 6).map((a) => (
              <div key={a.id} className="flex items-baseline justify-between gap-2 text-xs">
                <span className="truncate font-medium text-slate-600 dark:text-slate-300">
                  {a.action.replace(/[._]/g, ' ')}
                </span>
                <span className="shrink-0 text-slate-400">{new Date(a.created_at).toLocaleDateString('en-IN')}</span>
              </div>
            ))}
            {dash.recent_activity.length === 0 && <div className="text-sm text-slate-400">No activity yet.</div>}
          </div>
        </div>
      </div>

      {/* receivables strip */}
      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        <StatCard label="Receivables outstanding" value={inr(dash.receivables_outstanding)} tone={Number(dash.receivables_outstanding) > 0 ? 'default' : 'positive'} />
        <StatCard label="Overdue" value={inr(dash.receivables_overdue)} tone={Number(dash.receivables_overdue) > 0 ? 'negative' : 'positive'} />
        <StatCard label="Budget alerts" value={dash.budget_alerts} tone={dash.budget_alerts > 0 ? 'warning' : 'positive'} hint={dash.budget_alerts > 0 ? 'Categories trending over budget' : 'All budgets on track'} />
      </div>
    </div>
  )
}

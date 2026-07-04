import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCcw, Sparkles, X } from 'lucide-react'
import { EmptyState, PageHeader, StatusBadge } from '../components/ui'
import { EmptyInsights } from '../components/illustrations'
import { api } from '../lib/api'
import { useToast } from '../lib/toast'
import type { HealthOut, Insight } from '../lib/types'

export default function InsightsPage() {
  const queryClient = useQueryClient()
  const { data: insights = [], isFetching } = useQuery({
    queryKey: ['insights'],
    queryFn: async () => (await api.get<Insight[]>('/insights')).data,
  })
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: async () => (await api.get<HealthOut>('/health-score')).data,
  })

  const toast = useToast()
  const refresh = useMutation({
    mutationFn: async () => api.post('/insights/refresh'),
    onSuccess: () => {
      toast.success('Re-analyzed', 'Insights refreshed from your latest data.')
      void queryClient.invalidateQueries({ queryKey: ['insights'] })
    },
  })
  const dismiss = useMutation({
    mutationFn: async (id: number) => api.post(`/insights/${id}/dismiss`),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['insights'] }),
  })

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="AI Insights"
        subtitle="Every recommendation explains its reasoning — no vague advice."
        actions={
          <button className="btn-secondary" onClick={() => refresh.mutate()} disabled={refresh.isPending || isFetching}>
            <RefreshCcw className="h-4 w-4" /> Re-analyze
          </button>
        }
      />

      {health && (
        <div className="card mb-4 p-4">
          <h3 className="mb-3 text-sm font-semibold">Health score breakdown — {Math.round(health.score)}/100 (grade {health.grade})</h3>
          <div className="grid gap-2 sm:grid-cols-2">
            {Object.entries(health.components)
              .sort(([, a], [, b]) => a.score - b.score)
              .map(([name, c]) => (
                <div key={name} className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold capitalize">{name.replace(/_/g, ' ')}</span>
                    <span className="tabular-nums text-slate-500">{Math.round(c.score)}/100 · weight {Math.round(c.weight * 100)}%</span>
                  </div>
                  <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div
                      className={`h-full rounded-full ${c.score >= 70 ? 'bg-emerald-500' : c.score >= 45 ? 'bg-amber-500' : 'bg-rose-500'}`}
                      style={{ width: `${c.score}%` }}
                    />
                  </div>
                  <p className="mt-1.5 text-xs text-slate-500">{c.detail}</p>
                </div>
              ))}
          </div>
        </div>
      )}

      <div className="space-y-3">
        {insights.length === 0 && (
          <EmptyState
            illustration={EmptyInsights}
            title="No active insights"
            body="The engine analyzes anomalies, liquidity, debt load, subscriptions, collections, and portfolio drift on every business event. Import data or run Re-analyze."
            action={
              <button className="btn-primary" onClick={() => refresh.mutate()}>
                <Sparkles className="h-4 w-4" /> Run analysis
              </button>
            }
          />
        )}
        {insights.map((ins) => (
          <div key={ins.id} className="card p-4">
            <div className="flex items-start gap-3">
              <StatusBadge value={ins.severity} />
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold">{ins.title}</div>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{ins.explanation}</p>
                {ins.recommendation && (
                  <p className="mt-2 rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-800 dark:bg-brand-950 dark:text-brand-200">
                    <b>Do this:</b> {ins.recommendation}
                  </p>
                )}
                <div className="mt-2 text-xs text-slate-400">
                  {ins.insight_type.replace(/_/g, ' ')} · {new Date(ins.created_at).toLocaleString('en-IN')}
                </div>
              </div>
              <button
                className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-100 hover:text-slate-500 dark:hover:bg-slate-800"
                onClick={() => dismiss.mutate(ins.id)}
                title="Dismiss"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

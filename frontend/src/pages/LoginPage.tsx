import { BarChart3, Check, ShieldCheck, Sparkles, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiErrorMessage } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useToast } from '../lib/toast'
import { ErrorNote } from '../components/ui'

const HIGHLIGHTS = [
  { icon: BarChart3, title: 'One connected system', body: 'Expenses, invoices, loans and investments feed a single financial picture.' },
  { icon: Sparkles, title: 'AI that explains itself', body: 'Every insight tells you what it found and exactly what to do about it.' },
  { icon: ShieldCheck, title: 'Bank-grade controls', body: 'Multi-tenant, RBAC, audit-logged, and rate-limited by default.' },
]

export default function LoginPage() {
  const { login, register } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState({
    email: '',
    password: '',
    full_name: '',
    workspace_name: '',
    workspace_kind: 'individual',
    monthly_income: '',
  })

  const set = (key: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [key]: e.target.value }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (mode === 'login') {
        await login(form.email, form.password)
        toast.success('Welcome back')
      } else {
        await register({
          email: form.email,
          password: form.password,
          full_name: form.full_name,
          workspace_name: form.workspace_name || `${form.full_name}'s Workspace`,
          workspace_kind: form.workspace_kind,
          monthly_income: form.monthly_income || '0',
        })
        toast.success('Workspace created', 'Your financial OS is ready.')
      }
      navigate('/')
    } catch (err) {
      setError(apiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const fillDemo = () => {
    setMode('login')
    setForm((f) => ({ ...f, email: 'demo@finsight360.in', password: 'demo1234' }))
  }

  return (
    <div className="flex min-h-screen">
      {/* hero */}
      <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-gradient-to-br from-brand-700 via-brand-800 to-ink-950 p-12 text-white lg:flex">
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-400/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-brand-500/20 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10 backdrop-blur">
            <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none">
              <path d="M4 16 L10 9 L14 12 L20 5" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="20" cy="5" r="1.8" fill="white" />
            </svg>
          </div>
          <div>
            <div className="text-lg font-extrabold tracking-tight">FinSight 360</div>
            <div className="text-xs text-white/60">Financial Operating System</div>
          </div>
        </div>

        <div className="relative">
          <h1 className="max-w-md text-4xl font-extrabold leading-tight tracking-tight">
            Every rupee, every decision — in one intelligent workspace.
          </h1>
          <p className="mt-4 max-w-md text-white/70">
            For individuals, freelancers, and small businesses who want clarity, not just charts.
          </p>
          <div className="mt-10 space-y-5">
            {HIGHLIGHTS.map(({ icon: Icon, title, body }) => (
              <div key={title} className="flex gap-4">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 backdrop-blur">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <div className="font-semibold">{title}</div>
                  <div className="text-sm text-white/60">{body}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative flex items-center gap-6 text-sm text-white/60">
          <span className="flex items-center gap-1.5"><TrendingUp className="h-4 w-4" /> 8-pillar health score</span>
          <span className="flex items-center gap-1.5"><Check className="h-4 w-4" /> GST invoicing</span>
          <span className="flex items-center gap-1.5"><Check className="h-4 w-4" /> EMI & FOIR</span>
        </div>
      </div>

      {/* form */}
      <div className="flex w-full items-center justify-center bg-ink-50 p-6 dark:bg-ink-950 lg:w-1/2">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-brand-700 shadow-glow">
                <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none">
                  <path d="M4 16 L10 9 L14 12 L20 5" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
                  <circle cx="20" cy="5" r="1.8" fill="white" />
                </svg>
              </div>
              <div>
                <div className="text-lg font-extrabold tracking-tight">FinSight 360</div>
                <div className="text-xs text-ink-400">Financial Operating System</div>
              </div>
            </div>
          </div>

          <h2 className="text-2xl font-bold tracking-tight">
            {mode === 'login' ? 'Sign in to your workspace' : 'Create your workspace'}
          </h2>
          <p className="mt-1 text-sm text-ink-500 dark:text-ink-400">
            {mode === 'login' ? 'Welcome back. Let’s get you to your money.' : 'A minute to set up, a lifetime of clarity.'}
          </p>

          <div className="mt-6 grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1 dark:bg-ink-900">
            {(['login', 'register'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`rounded-lg py-2 text-sm font-semibold transition-all ${
                  mode === m ? 'bg-white text-ink-900 shadow-sm dark:bg-ink-800 dark:text-white' : 'text-ink-500'
                }`}
              >
                {m === 'login' ? 'Sign in' : 'Create workspace'}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="mt-6 space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label className="label">Full name</label>
                  <input className="input" required value={form.full_name} onChange={set('full_name')} placeholder="Meera Sharma" />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="label">Workspace</label>
                    <input className="input" placeholder="Meera Design Studio" value={form.workspace_name} onChange={set('workspace_name')} />
                  </div>
                  <div>
                    <label className="label">Type</label>
                    <select className="input" value={form.workspace_kind} onChange={set('workspace_kind')}>
                      <option value="individual">Individual</option>
                      <option value="freelancer">Freelancer</option>
                      <option value="business">Small business</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="label">Monthly income (₹)</label>
                  <input className="input" type="number" min="0" value={form.monthly_income} onChange={set('monthly_income')} placeholder="Used for FOIR & health scoring" />
                </div>
              </>
            )}
            <div>
              <label className="label">Email</label>
              <input className="input" type="email" required value={form.email} onChange={set('email')} placeholder="you@company.in" />
            </div>
            <div>
              <label className="label">Password</label>
              <input className="input" type="password" required minLength={8} value={form.password} onChange={set('password')} placeholder="••••••••" />
            </div>
            <ErrorNote message={error} />
            <button className="btn-primary w-full py-3" disabled={busy}>
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create workspace'}
            </button>
          </form>

          <button
            onClick={fillDemo}
            className="mt-4 w-full rounded-xl border border-dashed border-slate-300 py-2.5 text-sm font-medium text-ink-500 transition-colors hover:border-brand-400 hover:text-brand-600 dark:border-slate-700"
          >
            ✨ Try the live demo — prefill demo credentials
          </button>
        </div>
      </div>
    </div>
  )
}

import { Banknote } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiErrorMessage } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ErrorNote } from '../components/ui'

export default function LoginPage() {
  const { login, register } = useAuth()
  const navigate = useNavigate()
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
      } else {
        await register({
          email: form.email,
          password: form.password,
          full_name: form.full_name,
          workspace_name: form.workspace_name || `${form.full_name}'s Workspace`,
          workspace_kind: form.workspace_kind,
          monthly_income: form.monthly_income || '0',
        })
      }
      navigate('/')
    } catch (err) {
      setError(apiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-50 via-brand-50 to-slate-100 p-4 dark:from-slate-950 dark:via-brand-950 dark:to-slate-900">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center justify-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-600 shadow-lg shadow-brand-600/30">
            <Banknote className="h-6 w-6 text-white" />
          </div>
          <div>
            <div className="text-lg font-extrabold leading-tight">FinSight 360</div>
            <div className="text-xs text-slate-500 dark:text-slate-400">AI-powered financial operating system</div>
          </div>
        </div>

        <div className="card p-6">
          <div className="mb-5 grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
            {(['login', 'register'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`rounded-md py-1.5 text-sm font-medium capitalize transition-colors ${
                  mode === m ? 'bg-white shadow-sm dark:bg-slate-700' : 'text-slate-500'
                }`}
              >
                {m === 'login' ? 'Sign in' : 'Create workspace'}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label className="label">Full name</label>
                  <input className="input" required value={form.full_name} onChange={set('full_name')} />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="label">Workspace</label>
                    <input className="input" placeholder="Asha Consulting" value={form.workspace_name} onChange={set('workspace_name')} />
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
              <input className="input" type="email" required value={form.email} onChange={set('email')} />
            </div>
            <div>
              <label className="label">Password</label>
              <input className="input" type="password" required minLength={8} value={form.password} onChange={set('password')} />
            </div>
            <ErrorNote message={error} />
            <button className="btn-primary w-full" disabled={busy}>
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create workspace'}
            </button>
          </form>
        </div>
        <p className="mt-4 text-center text-xs text-slate-400">
          Multi-tenant · RBAC · Audit-logged · Your data stays in your workspace
        </p>
      </div>
    </div>
  )
}

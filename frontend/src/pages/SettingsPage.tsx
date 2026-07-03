import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ErrorNote, PageHeader } from '../components/ui'
import { api, apiErrorMessage } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useToast } from '../lib/toast'
import type { AuditEntry, User } from '../lib/types'

export default function SettingsPage() {
  const { user, reload } = useAuth()
  const queryClient = useQueryClient()
  const toast = useToast()
  const isAdmin = user && ['owner', 'admin'].includes(user.role)

  const [profile, setProfile] = useState({ full_name: user?.full_name ?? '', monthly_income: user?.monthly_income ?? '' })
  const [profileMsg, setProfileMsg] = useState<string | null>(null)
  const [invite, setInvite] = useState({ email: '', password: '', full_name: '', role: 'member' })
  const [inviteErr, setInviteErr] = useState<string | null>(null)

  const { data: users = [] } = useQuery({
    queryKey: ['users'],
    queryFn: async () => (await api.get<User[]>('/auth/users')).data,
    enabled: Boolean(isAdmin),
  })
  const { data: audit = [] } = useQuery({
    queryKey: ['audit'],
    queryFn: async () => (await api.get<AuditEntry[]>('/audit')).data,
    enabled: Boolean(isAdmin),
  })

  const saveProfile = useMutation({
    mutationFn: async () => api.patch('/auth/me', profile),
    onSuccess: async () => {
      setProfileMsg('Saved.')
      toast.success('Profile updated', 'FOIR & health scoring will use the new income.')
      await reload()
    },
    onError: (e) => setProfileMsg(apiErrorMessage(e)),
  })
  const sendInvite = useMutation({
    mutationFn: async () => api.post('/auth/users', invite),
    onSuccess: () => {
      setInviteErr(null)
      toast.success('Member invited', `${invite.full_name} · ${invite.role}`)
      setInvite({ email: '', password: '', full_name: '', role: 'member' })
      void queryClient.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (e) => setInviteErr(apiErrorMessage(e)),
  })

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Settings" subtitle="Profile, workspace members, audit trail." />

      <div className="card mb-4 p-5">
        <h3 className="mb-3 text-sm font-semibold">Profile</h3>
        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="label">Full name</label>
            <input className="input" value={profile.full_name} onChange={(e) => setProfile((p) => ({ ...p, full_name: e.target.value }))} />
          </div>
          <div>
            <label className="label">Monthly income (₹)</label>
            <input className="input" type="number" min="0" value={profile.monthly_income} onChange={(e) => setProfile((p) => ({ ...p, monthly_income: e.target.value }))} />
            <p className="mt-1 text-xs text-slate-400">Drives FOIR, affordability, and health scoring.</p>
          </div>
          <div className="flex items-end">
            <button className="btn-primary" onClick={() => saveProfile.mutate()} disabled={saveProfile.isPending}>Save</button>
          </div>
        </div>
        {profileMsg && <p className="mt-2 text-xs text-slate-500">{profileMsg}</p>}
      </div>

      {isAdmin && (
        <>
          <div className="card mb-4 p-5">
            <h3 className="mb-3 text-sm font-semibold">Workspace members</h3>
            <div className="mb-4 space-y-2">
              {users.map((u) => (
                <div key={u.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-800">
                  <div>
                    <span className="font-medium">{u.full_name}</span>
                    <span className="ml-2 text-slate-400">{u.email}</span>
                  </div>
                  <span className="badge bg-slate-100 capitalize text-slate-600 dark:bg-slate-800 dark:text-slate-300">{u.role}</span>
                </div>
              ))}
            </div>
            <div className="grid items-end gap-2 sm:grid-cols-5">
              <div><label className="label">Name</label><input className="input" value={invite.full_name} onChange={(e) => setInvite((i) => ({ ...i, full_name: e.target.value }))} /></div>
              <div><label className="label">Email</label><input className="input" value={invite.email} onChange={(e) => setInvite((i) => ({ ...i, email: e.target.value }))} /></div>
              <div><label className="label">Temp password</label><input className="input" value={invite.password} onChange={(e) => setInvite((i) => ({ ...i, password: e.target.value }))} /></div>
              <div>
                <label className="label">Role</label>
                <select className="input" value={invite.role} onChange={(e) => setInvite((i) => ({ ...i, role: e.target.value }))}>
                  {['admin', 'accountant', 'advisor', 'member', 'viewer'].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
              <button className="btn-primary" disabled={!invite.email || !invite.password || sendInvite.isPending} onClick={() => sendInvite.mutate()}>
                Invite
              </button>
            </div>
            <div className="mt-2"><ErrorNote message={inviteErr} /></div>
            <p className="mt-3 text-xs text-slate-400">
              Roles: <b>owner</b> full control · <b>admin</b> manage users & settings · <b>accountant</b> invoicing & books ·
              <b> advisor</b> read + recommendations · <b>member</b> own finances · <b>viewer</b> read-only.
            </p>
          </div>

          <div className="card p-5">
            <h3 className="mb-3 text-sm font-semibold">Audit trail</h3>
            <div className="max-h-96 space-y-1 overflow-y-auto">
              {audit.map((a) => (
                <div key={a.id} className="flex items-baseline justify-between gap-3 border-b border-slate-100 py-1.5 text-xs last:border-0 dark:border-slate-800/60">
                  <span className="font-mono font-medium text-slate-600 dark:text-slate-300">{a.action}</span>
                  <span className="truncate text-slate-400">{a.entity_type}{a.entity_id ? ` #${a.entity_id}` : ''}</span>
                  <span className="shrink-0 text-slate-400">{new Date(a.created_at).toLocaleString('en-IN')}</span>
                </div>
              ))}
              {audit.length === 0 && <div className="py-4 text-sm text-slate-400">No audit entries yet.</div>}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

import { useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  Bell,
  CreditCard,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  ReceiptIndianRupee,
  Search,
  Settings,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Notification } from '../lib/types'
import { CommandPalette } from './CommandPalette'

const NAV_GROUPS: { heading: string; items: { to: string; label: string; icon: typeof LayoutDashboard }[] }[] = [
  {
    heading: 'Overview',
    items: [{ to: '/', label: 'Workspace', icon: LayoutDashboard }],
  },
  {
    heading: 'Money',
    items: [
      { to: '/expenses', label: 'Expenses', icon: ReceiptIndianRupee },
      { to: '/invoices', label: 'Invoices', icon: FileText },
      { to: '/loans', label: 'Loans', icon: CreditCard },
    ],
  },
  {
    heading: 'Growth',
    items: [
      { to: '/goals', label: 'Goals', icon: Target },
      { to: '/investments', label: 'Investments', icon: TrendingUp },
      { to: '/insights', label: 'AI Insights', icon: Sparkles },
    ],
  },
  {
    heading: 'System',
    items: [{ to: '/settings', label: 'Settings', icon: Settings }],
  },
]

function BrandMark() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 shadow-glow">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none">
          <path d="M4 16 L10 9 L14 12 L20 5" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="20" cy="5" r="1.8" fill="white" />
        </svg>
      </div>
      <div>
        <div className="text-sm font-extrabold leading-tight tracking-tight">FinSight 360</div>
        <div className="text-[11px] font-medium text-ink-400">Financial OS</div>
      </div>
    </div>
  )
}

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      {NAV_GROUPS.map((group) => (
        <div key={group.heading}>
          <div className="px-3 pb-1.5 text-[10px] font-bold uppercase tracking-widest text-ink-400">
            {group.heading}
          </div>
          <div className="space-y-0.5">
            {group.items.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                onClick={onNavigate}
                className={({ isActive }) =>
                  clsx(
                    'group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all',
                    isActive
                      ? 'bg-brand-50 text-brand-700 dark:bg-brand-950/70 dark:text-brand-200'
                      : 'text-ink-600 hover:bg-slate-100 dark:text-ink-300 dark:hover:bg-ink-800',
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-brand-600" />
                    )}
                    <Icon className={clsx('h-[18px] w-[18px]', isActive && 'text-brand-600 dark:text-brand-300')} />
                    {label}
                  </>
                )}
              </NavLink>
            ))}
          </div>
        </div>
      ))}
    </nav>
  )
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const queryClient = useQueryClient()
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [mobileNav, setMobileNav] = useState(false)
  const notifRef = useRef<HTMLDivElement>(null)
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen((open) => !open)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => setMobileNav(false), [location.pathname])

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const { data: notifications = [] } = useQuery({
    queryKey: ['notifications'],
    queryFn: async () => (await api.get<Notification[]>('/notifications')).data,
    refetchInterval: 30_000,
  })
  const unread = notifications.filter((n) => !n.is_read).length

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('fs360.theme', next ? 'dark' : 'light')
  }

  const markAllRead = async () => {
    await api.post('/notifications/read')
    void queryClient.invalidateQueries({ queryKey: ['notifications'] })
  }

  const profileBlock = (
    <div className="border-t border-slate-200/80 p-3 dark:border-slate-800">
      <div className="flex items-center gap-3 rounded-xl p-2">
        <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-brand-700 text-sm font-bold text-white">
          {user?.full_name?.[0]?.toUpperCase() ?? '?'}
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-semibold">{user?.full_name}</div>
          <div className="truncate text-xs capitalize text-ink-400">{user?.role} workspace</div>
        </div>
        <button
          onClick={() => {
            logout()
            navigate('/login')
          }}
          className="rounded-lg p-2 text-ink-400 transition-colors hover:bg-slate-100 hover:text-rose-600 dark:hover:bg-ink-800"
          title="Sign out"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex h-screen overflow-hidden">
      {/* desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200/80 bg-white dark:border-slate-800 dark:bg-ink-900 md:flex">
        <div className="px-5 py-5">
          <BrandMark />
        </div>
        <SidebarNav />
        {profileBlock}
      </aside>

      {/* mobile drawer */}
      {mobileNav && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-ink-950/50 backdrop-blur-sm animate-fade-in" onClick={() => setMobileNav(false)} />
          <aside className="absolute left-0 top-0 flex h-full w-72 animate-slide-up flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-ink-900">
            <div className="flex items-center justify-between px-5 py-5">
              <BrandMark />
              <button onClick={() => setMobileNav(false)} className="rounded-lg p-1.5 text-ink-400 hover:bg-slate-100 dark:hover:bg-ink-800">
                <X className="h-5 w-5" />
              </button>
            </div>
            <SidebarNav onNavigate={() => setMobileNav(false)} />
            {profileBlock}
          </aside>
        </div>
      )}

      {/* main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 shrink-0 items-center gap-3 border-b border-slate-200/80 bg-white/80 px-4 backdrop-blur-md dark:border-slate-800 dark:bg-ink-900/80">
          <button
            onClick={() => setMobileNav(true)}
            className="rounded-lg p-2 text-ink-500 hover:bg-slate-100 dark:hover:bg-ink-800 md:hidden"
          >
            <Menu className="h-5 w-5" />
          </button>
          <button
            onClick={() => setPaletteOpen(true)}
            className="flex w-full max-w-md items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm text-ink-400 transition-colors hover:border-slate-300 dark:border-slate-700 dark:bg-ink-950/40"
          >
            <Search className="h-4 w-4" />
            <span className="hidden sm:inline">Search or jump to…</span>
            <span className="sm:hidden">Search…</span>
            <kbd className="ml-auto hidden rounded-md border border-slate-300 px-1.5 py-0.5 text-[10px] font-semibold text-ink-400 dark:border-slate-600 sm:inline">
              Ctrl K
            </kbd>
          </button>
          <div className="ml-auto flex items-center gap-1">
            <button
              onClick={toggleTheme}
              className="rounded-xl p-2.5 text-ink-500 transition-colors hover:bg-slate-100 dark:hover:bg-ink-800"
              title="Toggle theme"
            >
              {dark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
            </button>
            <div className="relative" ref={notifRef}>
              <button
                onClick={() => setNotifOpen((o) => !o)}
                className="relative rounded-xl p-2.5 text-ink-500 transition-colors hover:bg-slate-100 dark:hover:bg-ink-800"
                title="Notifications"
              >
                <Bell className="h-[18px] w-[18px]" />
                {unread > 0 && (
                  <span className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white ring-2 ring-white dark:ring-ink-900">
                    {unread}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 top-12 z-40 w-80 animate-scale-in overflow-hidden rounded-xl border border-slate-200 bg-white shadow-pop dark:border-slate-700 dark:bg-ink-900">
                  <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-700">
                    <span className="text-sm font-semibold">Notifications</span>
                    {unread > 0 && (
                      <button onClick={markAllRead} className="text-xs font-semibold text-brand-600 hover:underline">
                        Mark all read
                      </button>
                    )}
                  </div>
                  <div className="max-h-80 overflow-y-auto">
                    {notifications.length === 0 && (
                      <div className="px-4 py-10 text-center text-sm text-ink-400">All caught up 🎉</div>
                    )}
                    {notifications.slice(0, 15).map((n) => (
                      <div
                        key={n.id}
                        className={clsx(
                          'border-b border-slate-100 px-4 py-3 text-sm dark:border-slate-800',
                          !n.is_read && 'bg-brand-50/50 dark:bg-brand-950/30',
                        )}
                      >
                        <div className="font-medium">{n.title}</div>
                        {n.body && <div className="mt-0.5 text-xs text-ink-500">{n.body}</div>}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>
        <main className="fs-canvas flex-1 overflow-y-auto p-4 md:p-6 lg:p-8">{children}</main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  )
}

import axios, { AxiosError } from 'axios'

const TOKEN_KEY = 'fs360.access'
const REFRESH_KEY = 'fs360.refresh'

export const tokenStore = {
  get access() {
    return localStorage.getItem(TOKEN_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  set(access: string, refresh: string) {
    localStorage.setItem(TOKEN_KEY, access)
    localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

export const api = axios.create({ baseURL: '/api/v1' })

api.interceptors.request.use((config) => {
  const token = tokenStore.access
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshing: Promise<void> | null = null

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const original = error.config
  if (error.response?.status === 401 && original && !original.headers['X-Retried']) {
    const refresh = tokenStore.refresh
    if (refresh) {
      refreshing ??= axios
        .post('/api/v1/auth/refresh', { refresh_token: refresh })
        .then(({ data }) => tokenStore.set(data.access_token, data.refresh_token))
        .catch(() => {
          tokenStore.clear()
          window.location.href = '/login'
        })
        .finally(() => {
          refreshing = null
        })
      await refreshing
      if (tokenStore.access) {
        original.headers['X-Retried'] = '1'
        return api.request(original)
      }
    } else if (!window.location.pathname.startsWith('/login')) {
      window.location.href = '/login'
    }
  }
  throw error
})

export function apiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown })?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`)
        .join('; ')
    }
    return error.message
  }
  return String(error)
}

export const inr = (value: string | number, digits = 0) =>
  Number(value).toLocaleString('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: digits,
  })

export const pct = (value: number, digits = 1) => `${(value * 100).toFixed(digits)}%`

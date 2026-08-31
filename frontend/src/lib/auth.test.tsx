import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, act } from '@testing-library/react'
import { AuthProvider, useAuth } from './auth'
import { api, tokenStore } from './api'

const DEMO_USER = {
  id: 1, tenant_id: 1, email: 'demo@finsight360.in',
  full_name: 'Demo User', role: 'owner', is_active: true,
}

function Probe() {
  const { user, loading, login, logout, register } = useAuth()
  return (
    <div>
      <span data-testid="loading">{String(loading)}</span>
      <span data-testid="user">{user ? user.email : 'anonymous'}</span>
      <button onClick={() => void login('demo@finsight360.in', 'demo1234')}>login</button>
      <button onClick={() => void register({ email: 'new@x.test' })}>register</button>
      <button onClick={logout}>logout</button>
    </div>
  )
}

function renderAuth() {
  return render(
    <AuthProvider>
      <Probe />
    </AuthProvider>,
  )
}

describe('AuthProvider', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.restoreAllMocks())

  it('settles as anonymous when there is no stored token, without calling the API', async () => {
    const get = vi.spyOn(api, 'get')
    renderAuth()
    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'))
    expect(screen.getByTestId('user')).toHaveTextContent('anonymous')
    expect(get).not.toHaveBeenCalled()
  })

  it('restores the session from a stored token on mount', async () => {
    tokenStore.set('access', 'refresh')
    vi.spyOn(api, 'get').mockResolvedValue({ data: DEMO_USER } as never)

    renderAuth()

    await waitFor(() => expect(screen.getByTestId('user')).toHaveTextContent('demo@finsight360.in'))
    expect(api.get).toHaveBeenCalledWith('/auth/me')
  })

  it('falls back to anonymous when the stored token is rejected', async () => {
    tokenStore.set('stale', 'stale')
    vi.spyOn(api, 'get').mockRejectedValue(new Error('401'))

    renderAuth()

    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'))
    expect(screen.getByTestId('user')).toHaveTextContent('anonymous')
  })

  it('stops loading even when the profile call fails', async () => {
    // The finally block matters: without it a failed /auth/me leaves the whole
    // app stuck on its loading screen.
    tokenStore.set('stale', 'stale')
    vi.spyOn(api, 'get').mockRejectedValue(new Error('boom'))
    renderAuth()
    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'))
  })

  it('login stores both tokens and loads the profile', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({
      data: { access_token: 'a1', refresh_token: 'r1' },
    } as never)
    vi.spyOn(api, 'get').mockResolvedValue({ data: DEMO_USER } as never)

    renderAuth()
    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'))
    await act(async () => void screen.getByText('login').click())

    expect(api.post).toHaveBeenCalledWith('/auth/login', {
      email: 'demo@finsight360.in', password: 'demo1234',
    })
    expect(tokenStore.access).toBe('a1')
    expect(tokenStore.refresh).toBe('r1')
    await waitFor(() => expect(screen.getByTestId('user')).toHaveTextContent('demo@finsight360.in'))
  })

  it('register signs the new user straight in', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({
      data: { access_token: 'a2', refresh_token: 'r2' },
    } as never)
    vi.spyOn(api, 'get').mockResolvedValue({ data: DEMO_USER } as never)

    renderAuth()
    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'))
    await act(async () => void screen.getByText('register').click())

    expect(api.post).toHaveBeenCalledWith('/auth/register', { email: 'new@x.test' })
    expect(tokenStore.access).toBe('a2')
  })

  it('logout clears the tokens as well as the in-memory user', async () => {
    // Clearing only state would leave a working token in localStorage for the
    // next person at the machine.
    tokenStore.set('a', 'r')
    vi.spyOn(api, 'get').mockResolvedValue({ data: DEMO_USER } as never)

    renderAuth()
    await waitFor(() => expect(screen.getByTestId('user')).toHaveTextContent('demo@finsight360.in'))
    await act(async () => void screen.getByText('logout').click())

    expect(screen.getByTestId('user')).toHaveTextContent('anonymous')
    expect(tokenStore.access).toBeNull()
    expect(tokenStore.refresh).toBeNull()
  })

  it('starts in the loading state so guarded routes do not flash the login page', () => {
    tokenStore.set('a', 'r')
    vi.spyOn(api, 'get').mockReturnValue(new Promise(() => {}) as never)
    renderAuth()
    expect(screen.getByTestId('loading')).toHaveTextContent('true')
  })
})

describe('useAuth', () => {
  it('fails loudly when used outside the provider', () => {
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<Probe />)).toThrow(/useAuth outside AuthProvider/)
    consoleError.mockRestore()
  })
})

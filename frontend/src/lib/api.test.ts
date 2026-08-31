import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import axios, { AxiosError, AxiosHeaders } from 'axios'
import { api, apiErrorMessage, inr, pct, tokenStore } from './api'
import { setPath } from '../test/setup'

describe('tokenStore', () => {
  beforeEach(() => localStorage.clear())

  it('stores both tokens under namespaced keys', () => {
    tokenStore.set('access-1', 'refresh-1')
    expect(localStorage.getItem('fs360.access')).toBe('access-1')
    expect(localStorage.getItem('fs360.refresh')).toBe('refresh-1')
  })

  it('reads back what it stored', () => {
    tokenStore.set('access-1', 'refresh-1')
    expect(tokenStore.access).toBe('access-1')
    expect(tokenStore.refresh).toBe('refresh-1')
  })

  it('returns null before anything is stored', () => {
    expect(tokenStore.access).toBeNull()
    expect(tokenStore.refresh).toBeNull()
  })

  it('clear removes both tokens, not just the access one', () => {
    tokenStore.set('access-1', 'refresh-1')
    tokenStore.clear()
    expect(tokenStore.access).toBeNull()
    expect(tokenStore.refresh).toBeNull()
  })

  it('set overwrites an existing pair', () => {
    tokenStore.set('old-a', 'old-r')
    tokenStore.set('new-a', 'new-r')
    expect(tokenStore.access).toBe('new-a')
    expect(tokenStore.refresh).toBe('new-r')
  })

  it('leaves unrelated localStorage keys alone', () => {
    localStorage.setItem('unrelated', 'keep me')
    tokenStore.set('a', 'r')
    tokenStore.clear()
    expect(localStorage.getItem('unrelated')).toBe('keep me')
  })
})

describe('request interceptor', () => {
  beforeEach(() => localStorage.clear())

  interface SentConfig {
    headers: Record<string, string>
  }

  // The interceptor is registered on the shared client, so run the registered
  // handler directly rather than issuing a network call.
  function runRequestInterceptors(config: SentConfig): SentConfig {
    const { handlers } = api.interceptors.request as unknown as {
      handlers: { fulfilled: (c: SentConfig) => SentConfig }[]
    }
    return handlers.reduce<SentConfig>((acc, h) => h.fulfilled(acc), config)
  }

  it('attaches a bearer header when a token is stored', () => {
    tokenStore.set('token-abc', 'r')
    expect(runRequestInterceptors({ headers: {} }).headers.Authorization).toBe('Bearer token-abc')
  })

  it('sends no Authorization header when signed out', () => {
    expect(runRequestInterceptors({ headers: {} }).headers.Authorization).toBeUndefined()
  })

  it('targets the versioned API prefix', () => {
    expect(api.defaults.baseURL).toBe('/api/v1')
  })
})

describe('apiErrorMessage', () => {
  function axiosErrorWith(data: unknown, status = 400) {
    const error = new AxiosError('Request failed')
    error.response = {
      data,
      status,
      statusText: '',
      headers: {},
      config: { headers: new AxiosHeaders() },
    }
    return error
  }

  it('prefers a plain string detail from the API', () => {
    expect(apiErrorMessage(axiosErrorWith({ detail: 'Invoice already paid' })))
      .toBe('Invoice already paid')
  })

  it('flattens FastAPI validation errors into one readable line', () => {
    const error = axiosErrorWith({
      detail: [
        { loc: ['body', 'amount'], msg: 'must be greater than 0' },
        { loc: ['body', 'category'], msg: 'field required' },
      ],
    }, 422)
    expect(apiErrorMessage(error))
      .toBe('amount: must be greater than 0; category: field required')
  })

  it('drops the leading loc segment, which is always the request part', () => {
    const error = axiosErrorWith({ detail: [{ loc: ['body', 'client', 'gstin'], msg: 'invalid' }] }, 422)
    expect(apiErrorMessage(error)).toBe('client.gstin: invalid')
  })

  it('falls back to the axios message when there is no detail', () => {
    expect(apiErrorMessage(axiosErrorWith({}))).toBe('Request failed')
  })

  it('falls back to the axios message when detail is neither string nor array', () => {
    expect(apiErrorMessage(axiosErrorWith({ detail: { nested: true } }))).toBe('Request failed')
  })

  it('handles a network error with no response at all', () => {
    expect(apiErrorMessage(new AxiosError('Network Error'))).toBe('Network Error')
  })

  it('stringifies anything that is not an axios error', () => {
    expect(apiErrorMessage(new Error('boom'))).toBe('Error: boom')
    expect(apiErrorMessage('plain string')).toBe('plain string')
  })
})

describe('currency and percentage formatting', () => {
  it('formats whole rupees with the Indian digit grouping', () => {
    // 12,34,567 rather than 1,234,567 — lakhs and crores, not thousands.
    const formatted = inr(1234567)
    expect(formatted).toContain('12,34,567')
    expect(formatted).toMatch(/^₹/)
  })

  it('rounds to whole rupees by default', () => {
    expect(inr(1999.6)).toContain('2,000')
  })

  it('keeps decimals when asked', () => {
    expect(inr(1999.55, 2)).toContain('1,999.55')
  })

  it('accepts the string amounts the API returns for decimal columns', () => {
    expect(inr('45000')).toBe(inr(45000))
  })

  it('formats zero and negatives', () => {
    expect(inr(0)).toContain('0')
    expect(inr(-5000)).toContain('5,000')
  })

  it('renders a ratio as a percentage with one decimal by default', () => {
    expect(pct(0.1234)).toBe('12.3%')
  })

  it('honours a requested precision', () => {
    expect(pct(0.1234, 2)).toBe('12.34%')
    expect(pct(0.1234, 0)).toBe('12%')
  })

  it('handles zero and negative ratios', () => {
    expect(pct(0)).toBe('0.0%')
    expect(pct(-0.05)).toBe('-5.0%')
  })
})

describe('401 refresh flow', () => {
  type PostSpy = ReturnType<typeof vi.fn>
  let post: PostSpy

  function runResponseRejection(error: AxiosError): Promise<unknown> {
    const { handlers } = api.interceptors.response as unknown as {
      handlers: { rejected: (e: AxiosError) => Promise<unknown> }[]
    }
    return handlers[0].rejected(error)
  }

  function unauthorized(headers: Record<string, string> = {}) {
    const error = new AxiosError('Unauthorized')
    error.config = { headers: headers as never, url: '/transactions' } as never
    error.response = {
      data: {}, status: 401, statusText: '', headers: {},
      config: { headers: new AxiosHeaders() },
    }
    return error
  }

  beforeEach(() => {
    localStorage.clear()
    setPath('/dashboard')
    post = vi.spyOn(axios, 'post') as unknown as PostSpy
  })

  afterEach(() => vi.restoreAllMocks())

  it('exchanges the refresh token and stores the new pair', async () => {
    tokenStore.set('stale', 'refresh-1')
    post.mockResolvedValue({ data: { access_token: 'fresh', refresh_token: 'refresh-2' } } as never)
    const request = vi.spyOn(api, 'request').mockResolvedValue({ data: 'ok' } as never)

    await runResponseRejection(unauthorized())

    expect(post).toHaveBeenCalledWith('/api/v1/auth/refresh', { refresh_token: 'refresh-1' })
    expect(tokenStore.access).toBe('fresh')
    expect(tokenStore.refresh).toBe('refresh-2')
    expect(request).toHaveBeenCalled()
  })

  it('marks the retry so a second 401 cannot loop forever', async () => {
    tokenStore.set('stale', 'refresh-1')
    post.mockResolvedValue({ data: { access_token: 'fresh', refresh_token: 'refresh-2' } } as never)
    const request = vi.spyOn(api, 'request').mockResolvedValue({ data: 'ok' } as never)

    await runResponseRejection(unauthorized())

    const retried = request.mock.calls[0][0] as unknown as { headers: Record<string, string> }
    expect(retried.headers['X-Retried']).toBe('1')
  })

  it('does not attempt a second refresh for an already-retried request', async () => {
    tokenStore.set('stale', 'refresh-1')
    await expect(runResponseRejection(unauthorized({ 'X-Retried': '1' }))).rejects.toBeTruthy()
    expect(post).not.toHaveBeenCalled()
  })

  it('clears both tokens when the refresh itself is rejected', async () => {
    tokenStore.set('stale', 'expired-refresh')
    post.mockRejectedValue(new AxiosError('refresh expired'))

    await expect(runResponseRejection(unauthorized())).rejects.toBeTruthy()

    expect(tokenStore.access).toBeNull()
    expect(tokenStore.refresh).toBeNull()
    expect(window.location.href).toBe('/login')
  })

  it('sends an unauthenticated caller to the login page', async () => {
    await expect(runResponseRejection(unauthorized())).rejects.toBeTruthy()
    expect(post).not.toHaveBeenCalled()
    expect(window.location.href).toBe('/login')
  })

  it('does not redirect a 401 that happens on the login page itself', async () => {
    // A wrong password is a 401. Redirecting would reload the page and wipe the
    // error message the user needs to see.
    setPath('/login')
    await expect(runResponseRejection(unauthorized())).rejects.toBeTruthy()
    expect(window.location.href).not.toBe('/login')  // untouched, still the full URL
  })

  it('leaves non-401 failures untouched', async () => {
    const error = new AxiosError('Server error')
    error.config = { headers: {} as never } as never
    error.response = {
      data: {}, status: 500, statusText: '', headers: {},
      config: { headers: new AxiosHeaders() },
    }
    await expect(runResponseRejection(error)).rejects.toBe(error)
    expect(post).not.toHaveBeenCalled()
  })

  it('refreshes once for several requests that fail together', async () => {
    tokenStore.set('stale', 'refresh-1')
    let resolvePost: (v: unknown) => void = () => {}
    post.mockReturnValue(new Promise((resolve) => { resolvePost = resolve }) as never)
    vi.spyOn(api, 'request').mockResolvedValue({ data: 'ok' } as never)

    const inFlight = [
      runResponseRejection(unauthorized()),
      runResponseRejection(unauthorized()),
      runResponseRejection(unauthorized()),
    ]
    resolvePost({ data: { access_token: 'fresh', refresh_token: 'refresh-2' } })
    await Promise.all(inFlight)

    expect(post).toHaveBeenCalledTimes(1)
  })
})

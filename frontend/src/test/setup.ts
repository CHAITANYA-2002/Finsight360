import '@testing-library/jest-dom/vitest'
import { afterEach, vi } from 'vitest'
import { cleanup } from '@testing-library/react'

export const ORIGIN = 'http://localhost:3000'

// jsdom refuses real navigation, so any code that assigns window.location.href
// throws "Not implemented: navigation". The api client does exactly that when a
// refresh fails, so location is replaced with a plain object the tests can read.
// It keeps the full URL shape because axios reads location.href and location
// .protocol/.host when it works out whether a request is same-origin.
const location = {
  href: `${ORIGIN}/`,
  origin: ORIGIN,
  protocol: 'http:',
  host: 'localhost:3000',
  hostname: 'localhost',
  port: '3000',
  pathname: '/',
  search: '',
  hash: '',
  assign: vi.fn(),
  replace: vi.fn(),
  reload: vi.fn(),
  toString: () => location.href,
}

Object.defineProperty(window, 'location', {
  configurable: true,
  writable: true,
  value: location,
})

/** Point the stubbed location at a path, as if the SPA router were there. */
export function setPath(pathname: string) {
  location.pathname = pathname
  location.href = `${ORIGIN}${pathname}`
}

afterEach(() => {
  cleanup()
  localStorage.clear()
  setPath('/')
})

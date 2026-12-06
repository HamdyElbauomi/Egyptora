import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import type { Session } from './tokens'

// the tests run in node: give them the two browser pieces the session code uses
const store = new Map<string, string>()
const tab = new EventTarget()
vi.stubGlobal('window', tab)
vi.stubGlobal('localStorage', {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => void store.set(k, v),
  removeItem: (k: string) => void store.delete(k),
})

const KEY = 'egyptora.session'
const first: Session = { access: 'a1', refresh: 'r1', role: 'traveler' }
const second: Session = { access: 'a2', refresh: 'r2', role: 'traveler' }

/** what the browser does in this tab when another tab changes localStorage */
function otherTabSaves(session: Session | null) {
  if (session) store.set(KEY, JSON.stringify(session))
  else store.delete(KEY)
  tab.dispatchEvent(Object.assign(new Event('storage'), { key: KEY, newValue: session ? JSON.stringify(session) : null }))
}

let tokens: typeof import('./tokens')
let client: typeof import('@/api/client')
beforeAll(async () => {
  tokens = await import('./tokens')
  client = await import('@/api/client')
})

afterEach(() => {
  tokens.writeSession(null)
  vi.restoreAllMocks()
})

describe('sessions across tabs (FE-004, SEC-007)', () => {
  it('takes the session another tab saved, and its sign-out', () => {
    tokens.writeSession(first)
    otherTabSaves(second)
    expect(tokens.readSession()?.refresh).toBe('r2')
    otherTabSaves(null)
    expect(tokens.readSession()).toBeNull()
  })

  it('keeps the session when its refresh is refused because another tab refreshed first', async () => {
    tokens.writeSession(first)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
      if (url.includes('/auth/refresh')) {
        store.set(KEY, JSON.stringify(second)) // the other tab saved the new pair; its event comes later
        return new Response(JSON.stringify({ detail: 'ended' }), { status: 401 })
      }
      const ok = input instanceof Request && input.headers.get('Authorization') === 'Bearer a2'
      return new Response(JSON.stringify(ok ? { id: 1 } : { detail: 'expired' }), { status: ok ? 200 : 401 })
    })
    const res = await client.api.GET('/api/v1/me', { baseUrl: 'http://app.test', fetch: (r: Request) => fetch(r) })
    expect(res.response.status).toBe(200)
    expect(tokens.readSession()?.access).toBe('a2')
  })

  it('signs out when the refresh is refused and no other tab has a newer pair', async () => {
    tokens.writeSession(first)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => new Response('{}', { status: 401 }))
    const res = await client.api.GET('/api/v1/me', { baseUrl: 'http://app.test', fetch: (r: Request) => fetch(r) })
    expect(res.response.status).toBe(401)
    expect(tokens.readSession()).toBeNull()
  })
})

/** Keeps the signed-in session in localStorage. Every access is guarded: storage can be blocked. */

export type Role = 'traveler' | 'company' | 'admin'

export interface Session {
  access: string
  refresh: string
  role: Role
}

const KEY = 'egyptora.session'
let memory: Session | null = null
const listeners = new Set<() => void>()

export function readSession(): Session | null {
  if (memory) return memory
  try {
    const raw = localStorage.getItem(KEY)
    memory = raw ? (JSON.parse(raw) as Session) : null
  } catch {
    memory = null
  }
  return memory
}

export function writeSession(session: Session | null): void {
  memory = session
  try {
    if (session) localStorage.setItem(KEY, JSON.stringify(session))
    else localStorage.removeItem(KEY)
  } catch {
    // storage blocked: the session lives in memory until the tab closes
  }
  listeners.forEach((fn) => fn())
}

/** What is saved now, even if another tab saved it a moment ago and its storage event hasn't arrived yet. */
export function reloadSession(): Session | null {
  memory = null
  return readSession()
}

// Another tab signed in, out, or refreshed the tokens: take its session, so every tab uses the same one (FE-004).
// A refresh token works only once (SEC-007), so a tab must never keep using one another tab has swapped.
if (typeof window !== 'undefined') {
  window.addEventListener('storage', (e) => {
    if (e.key !== KEY && e.key !== null) return
    try {
      memory = e.newValue ? (JSON.parse(e.newValue) as Session) : null
    } catch {
      memory = null
    }
    listeners.forEach((fn) => fn())
  })
}

export function onSessionChange(fn: () => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

/** Where each role lands after signing in. */
export function homeFor(role: Role): string {
  if (role === 'company') return '/company'
  if (role === 'admin') return '/admin'
  return '/trips'
}

import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '@/auth/AuthProvider'
import { homeFor, type Role } from '@/auth/tokens'
import { Button } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { TextField } from '@/components/ui/TextField'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { PHOTOS } from '@/lib/photos'

const DEMO: { label: string; email: string }[] = [
  { label: 'Traveler', email: 'traveler1@egyptora.dev' },
  { label: 'Company', email: 'sunrise@egyptora.dev' },
  { label: 'Admin', email: 'admin@egyptora.dev' },
]

/** Only same-site paths are accepted as `next`, so the link can't send people elsewhere. */
function safeNext(next: string | null): string | null {
  return next && next.startsWith('/') && !next.startsWith('//') ? next : null
}

export function AuthPage({ mode }: { mode: 'sign-in' | 'sign-up' }) {
  const { session, signIn, signUp } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = safeNext(params.get('next'))
  const fromPlan = next === '/plan/build'

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [accepted, setAccepted] = useState(false) // PRIV-001: terms and privacy policy, needed to sign up
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (session && !busy) return <Navigate to={next ?? homeFor(session.role)} replace />

  const isUp = mode === 'sign-up'

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const role: Role = isUp ? await signUp(name.trim(), email.trim(), password) : await signIn(email.trim(), password)
      navigate(next ?? homeFor(role), { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.')
      setBusy(false)
    }
  }

  const tabs = [
    { to: `/sign-in${next ? `?next=${encodeURIComponent(next)}` : ''}`, label: 'Sign in', active: !isUp },
    { to: `/sign-up${next ? `?next=${encodeURIComponent(next)}` : ''}`, label: 'Create account', active: isUp },
  ]

  return (
    <div className="flex min-h-dvh bg-canvas">
      <aside
        className="relative hidden w-[42.5%] shrink-0 flex-col justify-between bg-cover bg-center p-12 lg:flex"
        style={{ backgroundImage: `linear-gradient(180deg, rgba(23,18,13,.35), rgba(23,18,13,0) 30%, rgba(23,18,13,0) 55%, rgba(23,18,13,.75)), url("${PHOTOS.philae}")` }}
      >
        <Logo tone="light" />
        <div className="max-w-[440px]">
          <p className="font-display text-[40px] leading-[1.12] text-on-dark italic">“Make day 3 slower and find a hotel by the Nile.”</p>
          <p className="mt-5 text-[15px] text-on-dark-muted">Change your trip by asking. Egyptora shows exactly what changed — and what it costs.</p>
        </div>
      </aside>

      <div className="flex flex-1 flex-col px-4 py-6 sm:px-10">
        <div className="lg:hidden">
          <Logo />
        </div>
        <main className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[400px]">
            {fromPlan && (
              <p className="mb-8 flex gap-3 rounded-2xl bg-nile-soft px-4 py-3.5 text-[15px] text-nile-strong">
                <Icon name="check" size={18} className="mt-0.5 shrink-0" />
                Your answers are saved. {isUp ? 'Create an account' : 'Sign in'} and we’ll build your trip.
              </p>
            )}
            <Eyebrow>{isUp ? 'Start planning' : 'Welcome back'}</Eyebrow>
            <h1 className="mt-5 font-display text-[48px] leading-[1.08] sm:text-[60px]">
              {isUp ? (
                <>
                  Create your
                  <br />
                  account.
                </>
              ) : (
                <>
                  Sign in to
                  <br />
                  your trips.
                </>
              )}
            </h1>

            <nav aria-label="Sign in or create an account" className="mt-8 grid grid-cols-2 rounded-full bg-muted p-1">
              {tabs.map((t) => (
                <Link
                  key={t.label}
                  to={t.to}
                  replace
                  aria-current={t.active ? 'page' : undefined}
                  className={`rounded-full py-2.5 text-center text-sm transition-colors ${t.active ? 'bg-card font-semibold text-ink shadow-sm' : 'text-ink-2 hover:text-ink'}`}
                >
                  {t.label}
                </Link>
              ))}
            </nav>

            <form onSubmit={submit} className="mt-7 flex flex-col gap-5">
              {isUp && (
                <TextField label="Your name" icon="user" autoComplete="name" required minLength={2} placeholder="Sara Ali" value={name} onChange={(e) => setName(e.target.value)} />
              )}
              <TextField label="Email" icon="user" type="email" autoComplete="email" required placeholder="sara@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
              <TextField
                label="Password"
                icon="shield"
                type="password"
                autoComplete={isUp ? 'new-password' : 'current-password'}
                required
                minLength={isUp ? 8 : undefined}
                hint={isUp ? 'At least 8 characters' : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              {!isUp && (
                <Link to="/forgot-password" className="-mt-2 self-end text-sm font-semibold text-terracotta-strong hover:underline">
                  Forgot your password?
                </Link>
              )}
              {isUp && (
                <label className="flex items-start gap-3 text-sm text-ink-2">
                  <input type="checkbox" required className="mt-0.5 size-4 accent-[#b5552e]" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
                  <span>
                    I accept the{' '}
                    <Link to="/terms" target="_blank" className="font-semibold text-terracotta-strong hover:underline">
                      terms of service
                    </Link>{' '}
                    and the{' '}
                    <Link to="/privacy" target="_blank" className="font-semibold text-terracotta-strong hover:underline">
                      privacy policy
                    </Link>
                    .
                  </span>
                </label>
              )}
              {error && (
                <p role="alert" className="flex gap-2 rounded-xl bg-terracotta-soft px-4 py-3 text-[15px] text-terracotta-strong">
                  <Icon name="alert" size={18} className="mt-0.5 shrink-0" />
                  {error}
                </p>
              )}
              <Button type="submit" size="lg" icon="arrowR" loading={busy} className="mt-1 w-full">
                {isUp ? 'Create account' : 'Sign in'}
              </Button>
            </form>

            <div className="my-6 flex items-center gap-4 text-xs text-ink-4">
              <span className="h-px flex-1 bg-line-divider" />
              or
              <span className="h-px flex-1 bg-line-divider" />
            </div>
            <p className="flex items-center gap-2 text-sm text-ink-2">
              <Icon name="briefcase" size={18} />
              Tourism company?
              <Link to="/partner/sign-up" className="font-semibold text-terracotta hover:text-terracotta-strong">
                List your hotel offers
              </Link>
            </p>
            {!isUp && <p className="mt-1.5 pl-[26px] text-xs text-ink-4">Partners sign in with the form above.</p>}

            {import.meta.env.DEV && !isUp && (
              <div className="mt-8 rounded-2xl border border-dashed border-line-strong p-4">
                <p className="eyebrow text-ink-3">Demo accounts (dev only)</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {DEMO.map((d) => (
                    <Button
                      key={d.email}
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setEmail(d.email)
                        setPassword('egyptora123')
                      }}
                    >
                      {d.label}
                    </Button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  )
}

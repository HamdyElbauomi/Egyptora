import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useForgotPassword, useResetPassword, useVerifyEmail } from '@/api/account'
import { useAuth } from '@/auth/AuthProvider'
import { homeFor } from '@/auth/tokens'
import { Button, ButtonLink } from '@/components/ui/Button'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { TextField } from '@/components/ui/TextField'

/** Pages opened from email links (SEC-013): confirm the email, ask for a reset link, choose a new password. */

function Frame({ eyebrow, title, children }: { eyebrow: string; title: string; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col bg-canvas px-4 py-6 sm:px-12">
      <Logo size="sm" />
      <main className="flex flex-1 items-center justify-center py-10">
        <div className="w-full max-w-[420px]">
          <Eyebrow>{eyebrow}</Eyebrow>
          <h1 className="mt-5 font-display text-[40px] leading-[1.1] sm:text-[48px]">{title}</h1>
          <div className="mt-7">{children}</div>
        </div>
      </main>
    </div>
  )
}

function Notice({ tone, children }: { tone: 'ok' | 'error'; children: ReactNode }) {
  const cls = tone === 'ok' ? 'bg-nile-soft text-nile-strong' : 'bg-terracotta-soft text-terracotta-strong'
  return (
    <p role={tone === 'error' ? 'alert' : 'status'} className={`flex gap-2 rounded-xl px-4 py-3 text-[15px] ${cls}`}>
      <Icon name={tone === 'ok' ? 'check' : 'alert'} size={18} className="mt-0.5 shrink-0" />
      <span>{children}</span>
    </p>
  )
}

export function VerifyEmailPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const verify = useVerifyEmail()
  const { session } = useAuth()
  const sent = useRef(false)

  useEffect(() => {
    // the link is single-use: send it once, even when React runs effects twice in development
    if (!token || sent.current) return
    sent.current = true
    verify.mutate(token)
  }, [token, verify])

  const next = session ? homeFor(session.role) : '/sign-in'
  return (
    <Frame eyebrow="Your account" title="Confirm your email.">
      {!token ? (
        <Notice tone="error">This link is missing its code. Open the link from the email again.</Notice>
      ) : verify.isError ? (
        <Notice tone="error">{verify.error.message}</Notice>
      ) : verify.isSuccess ? (
        <Notice tone="ok">Your email {verify.data.email} is confirmed. Thank you!</Notice>
      ) : (
        <p className="text-ink-2">Checking your link…</p>
      )}
      {(verify.isSuccess || verify.isError || !token) && (
        <ButtonLink to={next} icon="arrowR" className="mt-6">
          {session ? 'Continue' : 'Sign in'}
        </ButtonLink>
      )}
    </Frame>
  )
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const forgot = useForgotPassword()
  const submit = (e: FormEvent) => {
    e.preventDefault()
    forgot.mutate(email.trim())
  }
  return (
    <Frame eyebrow="Forgot your password?" title="Get a reset link.">
      {forgot.isSuccess ? (
        <Notice tone="ok">{forgot.data.detail} The link works for 30 minutes.</Notice>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-5">
          <p className="text-ink-2">Enter the email of your account and we’ll send you a link to choose a new password.</p>
          <TextField
            label="Email"
            icon="user"
            type="email"
            autoComplete="email"
            required
            placeholder="sara@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          {forgot.isError && <Notice tone="error">{forgot.error.message}</Notice>}
          <Button type="submit" size="lg" icon="arrowR" loading={forgot.isPending} className="w-full">
            Send the link
          </Button>
        </form>
      )}
      <p className="mt-6 text-sm text-ink-2">
        Remembered it?{' '}
        <Link to="/sign-in" className="font-semibold text-terracotta-strong hover:underline">
          Sign in
        </Link>
      </p>
    </Frame>
  )
}

export function ResetPasswordPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [password, setPassword] = useState('')
  const [again, setAgain] = useState('')
  const reset = useResetPassword()
  const mismatch = again.length > 0 && again !== password

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (mismatch) return
    reset.mutate({ token, new_password: password })
  }
  if (reset.isSuccess)
    return (
      <Frame eyebrow="Your account" title="Password changed.">
        <Notice tone="ok">{reset.data.detail}</Notice>
        <ButtonLink to="/sign-in" icon="arrowR" className="mt-6">
          Sign in
        </ButtonLink>
      </Frame>
    )
  return (
    <Frame eyebrow="Your account" title="Choose a new password.">
      {!token ? (
        <Notice tone="error">
          This link is missing its code.{' '}
          <Link to="/forgot-password" className="font-semibold underline">
            Ask for a new link
          </Link>
          .
        </Notice>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-5">
          <TextField
            label="New password"
            icon="shield"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            maxLength={72}
            hint="At least 8 characters"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <TextField
            label="New password again"
            icon="shield"
            type="password"
            autoComplete="new-password"
            required
            error={mismatch ? 'The two passwords are different' : undefined}
            value={again}
            onChange={(e) => setAgain(e.target.value)}
          />
          {reset.isError && (
            <Notice tone="error">
              {reset.error.message}{' '}
              <Link to="/forgot-password" className="font-semibold underline">
                Ask for a new link
              </Link>
            </Notice>
          )}
          <Button type="submit" size="lg" icon="arrowR" loading={reset.isPending} disabled={mismatch} className="w-full">
            Save the new password
          </Button>
        </form>
      )}
    </Frame>
  )
}

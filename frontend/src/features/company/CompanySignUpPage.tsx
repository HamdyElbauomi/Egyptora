import { useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { registerCompany } from '@/api/company'
import { useAuth } from '@/auth/AuthProvider'
import { homeFor } from '@/auth/tokens'
import { Button } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { TextField } from '@/components/ui/TextField'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { NILE_PHOTO } from '@/lib/photos'

const MAX_LICENSE_MB = 10
const LICENSE_TYPES = 'application/pdf,image/jpeg,image/png,image/webp'

const WHY = ['Free to join — we only check your license', 'Your offers appear inside travelers’ plans', 'See your price against the market']

/** C1 · Companies apply with their tourism license. They can sign in at once; offers go live after approval. */
export function CompanySignUpPage() {
  const { session, adoptTokens } = useAuth()
  const navigate = useNavigate()
  const fileInput = useRef<HTMLInputElement>(null)
  const [form, setForm] = useState({ company_name: '', license_no: '', owner_name: '', email: '', password: '', phone: '', website: '', city: '' })
  const [license, setLicense] = useState<File | null>(null)
  const [agreed, setAgreed] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (session && !busy) return <Navigate to={homeFor(session.role)} replace />

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value }))
  const tooBig = license !== null && license.size > MAX_LICENSE_MB * 1024 * 1024

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!license || tooBig || !agreed) return
    setError(null)
    setBusy(true)
    try {
      const out = await registerCompany({ ...form, license_file: license })
      adoptTokens(out)
      navigate('/company', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.')
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-dvh bg-canvas">
      <aside
        className="relative hidden w-[39%] max-w-[560px] shrink-0 flex-col justify-between bg-cover bg-center p-12 lg:flex"
        style={{ backgroundImage: `linear-gradient(180deg, rgba(23,18,13,.3), rgba(23,18,13,0) 35%, rgba(23,18,13,.82)), url("${NILE_PHOTO}")` }}
      >
        <Logo tone="light" />
        <div>
          <Eyebrow tone="light">For tourism companies</Eyebrow>
          <h2 className="mt-5 font-display text-[44px] leading-[1.12] text-on-dark">Sell rooms to travelers who already planned their trip.</h2>
          <ul className="mt-7 space-y-3.5">
            {WHY.map((w) => (
              <li key={w} className="flex items-center gap-3 text-[15px] text-on-dark-muted">
                <Icon name="check" size={18} className="text-on-dark" />
                {w}
              </li>
            ))}
          </ul>
        </div>
      </aside>

      <div className="flex flex-1 flex-col px-4 py-6 sm:px-10 lg:px-24">
        <div className="lg:hidden">
          <Logo size="md" />
        </div>
        <main className="flex flex-1 items-center py-10">
          <div className="w-full max-w-[690px]">
            <Eyebrow>Partner sign up</Eyebrow>
            <h1 className="mt-5 font-display text-[40px] leading-tight sm:text-[48px]">Tell us about your company</h1>
            <p className="mt-2 text-[15px] text-ink-2">We review every application before your offers go live. You can sign in right away.</p>

            <form onSubmit={submit} className="mt-8 grid gap-x-4 gap-y-5 sm:grid-cols-2">
              <TextField
                label="Company name"
                icon="briefcase"
                required
                minLength={2}
                placeholder="Sunrise Tours"
                value={form.company_name}
                onChange={set('company_name')}
              />
              <TextField label="Tourism license no." icon="file" required placeholder="ETAA-24-0118" value={form.license_no} onChange={set('license_no')} />
              <TextField label="Your name" icon="user" required minLength={2} autoComplete="name" value={form.owner_name} onChange={set('owner_name')} />
              <TextField
                label="Work email"
                icon="user"
                type="email"
                required
                autoComplete="email"
                placeholder="partners@company.eg"
                value={form.email}
                onChange={set('email')}
              />
              <TextField label="Phone" icon="chat" type="tel" autoComplete="tel" placeholder="+20 100 000 0000" value={form.phone} onChange={set('phone')} />
              <TextField label="City" icon="pin" autoComplete="address-level2" placeholder="Cairo" value={form.city} onChange={set('city')} />
              <TextField label="Website or Facebook page" icon="link" type="url" placeholder="https://" value={form.website} onChange={set('website')} />
              <TextField
                label="Password"
                icon="shield"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                hint="At least 8 characters"
                value={form.password}
                onChange={set('password')}
              />

              <div className="flex flex-wrap items-center gap-4 rounded-[18px] border-[1.5px] border-dashed border-line-strong bg-raised px-6 py-5 sm:col-span-2">
                <span className="grid size-12 shrink-0 place-items-center rounded-full bg-terracotta-soft text-terracotta">
                  <Icon name={license ? 'file' : 'upload'} size={22} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{license ? license.name : 'Upload your tourism license'}</p>
                  <p className={`mt-0.5 text-sm ${tooBig ? 'font-semibold text-terracotta' : 'text-ink-3'}`}>
                    {tooBig ? `That file is over ${MAX_LICENSE_MB} MB` : `PDF or photo, up to ${MAX_LICENSE_MB} MB. We review it within 1–2 working days.`}
                  </p>
                </div>
                <Button size="sm" variant="outline" onClick={() => fileInput.current?.click()}>
                  {license ? 'Change file' : 'Choose file'}
                </Button>
                <input
                  ref={fileInput}
                  type="file"
                  accept={LICENSE_TYPES}
                  className="hidden"
                  data-testid="license-input"
                  onChange={(e) => setLicense(e.target.files?.[0] ?? null)}
                />
              </div>

              <label className="flex items-start gap-3 text-sm text-ink-2 sm:col-span-2">
                <input type="checkbox" className="mt-0.5 size-4 accent-[#b5552e]" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
                <span>
                  I confirm this information is accurate and that I may list offers for this company, and I accept the{' '}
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

              {error && (
                <p role="alert" className="flex gap-2 rounded-xl bg-terracotta-soft px-4 py-3 text-[15px] text-terracotta-strong sm:col-span-2">
                  <Icon name="alert" size={18} className="mt-0.5 shrink-0" />
                  {error}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-5 sm:col-span-2">
                <p className="text-sm text-ink-2">
                  Already a partner?{' '}
                  <Link to="/sign-in" className="font-semibold text-terracotta hover:text-terracotta-strong">
                    Sign in
                  </Link>
                </p>
                <Button type="submit" size="lg" icon="arrowR" loading={busy} disabled={!license || tooBig || !agreed}>
                  Send for review
                </Button>
              </div>
            </form>
          </div>
        </main>
      </div>
    </div>
  )
}

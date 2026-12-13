import { Link } from 'react-router-dom'
import { useAuth } from '@/auth/AuthProvider'
import { homeFor } from '@/auth/tokens'
import { ButtonLink } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'

const LINKS = [
  { to: '/plan', label: 'Plan a trip' },
  { to: '/#destinations', label: 'Destinations' },
  { to: '/hotels', label: 'Hotels' },
  { to: '/scan', label: 'Scan a monument' },
  { to: '/partner/sign-up', label: 'For companies' },
]

/** Top bar for public pages. `onImage` is the transparent version that sits on the landing hero. */
export function PublicNav({ onImage = false }: { onImage?: boolean }) {
  const { session } = useAuth()
  const text = onImage ? 'text-on-dark' : 'text-ink'
  const soft = onImage ? 'text-on-dark/85 hover:text-on-dark' : 'text-ink-2 hover:text-ink'
  return (
    <header
      className={`relative z-10 print:hidden ${onImage ? '' : 'border-b border-line bg-canvas'}`}
    >
      <div className="mx-auto flex h-[72px] max-w-[1440px] items-center gap-6 px-4 sm:px-12 lg:h-[88px] lg:px-16">
        <Logo size="sm" tone={onImage ? 'light' : 'dark'} />
        <nav aria-label="Main" className="mx-auto hidden gap-8 lg:flex">
          {LINKS.map((l) => (
            <Link key={l.label} to={l.to} className={`text-sm transition-colors ${soft}`}>
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-5 lg:ml-0">
          <span className={`hidden items-center gap-1 text-sm font-semibold sm:flex ${text}`}>
            <Icon name="globe" size={18} /> EN
          </span>
          {session ? (
            <ButtonLink to={homeFor(session.role)} variant={onImage ? 'light' : 'primary'} icon="arrowR">
              {session.role === 'traveler' ? 'My trips' : 'Dashboard'}
            </ButtonLink>
          ) : (
            <>
              <Link to="/sign-in" className={`text-sm font-semibold ${text}`}>
                Sign in
              </Link>
              <ButtonLink to="/plan" variant={onImage ? 'light' : 'primary'} icon="arrowR" className="hidden sm:inline-flex">
                Start planning
              </ButtonLink>
            </>
          )}
        </div>
      </div>
    </header>
  )
}

/** The dark footer shared by public pages. */
export function PublicFooter() {
  const cols: [string, { to: string; label: string }[]][] = [
    ['Travelers', [{ to: '/plan', label: 'Plan a trip' }, { to: '/#destinations', label: 'Destinations' }, { to: '/hotels', label: 'Hotels' }, { to: '/scan', label: 'Scan a monument' }]],
    ['Companies', [{ to: '/partner/sign-up', label: 'Become a partner' }, { to: '/sign-in', label: 'Company sign in' }]],
    ['Egyptora', [{ to: '/shared/sample', label: 'Sample trip' }, { to: '/sign-up', label: 'Create an account' }]],
  ]
  return (
    <footer className="bg-inverse text-on-dark print:hidden">
      <div className="mx-auto max-w-[1440px] px-4 py-14 sm:px-12 lg:px-16 lg:py-16">
        <div className="flex flex-col gap-10 lg:flex-row lg:justify-between">
          <div className="max-w-[300px]">
            <Logo size="sm" tone="light" />
            <p className="mt-4 text-sm leading-relaxed text-on-dark-muted">
              Your trip across Egypt, planned by AI and priced by verified local companies.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-10 sm:grid-cols-3 lg:gap-24">
            {cols.map(([title, links]) => (
              <div key={title}>
                <p className="eyebrow text-sand">{title}</p>
                <ul className="mt-3 space-y-3">
                  {links.map((l) => (
                    <li key={l.label}>
                      <Link to={l.to} className="text-sm text-on-dark hover:text-sand">
                        {l.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
        <div className="mt-12 flex flex-wrap justify-between gap-4 border-t border-line-inverse pt-6 text-xs text-on-dark-muted">
          <span>© 2026 Egyptora. All rights reserved.</span>
          <nav aria-label="Legal" className="flex flex-wrap gap-5">
            <Link to="/privacy" className="hover:text-sand">
              Privacy
            </Link>
            <Link to="/terms" className="hover:text-sand">
              Terms
            </Link>
            <Link to="/refunds" className="hover:text-sand">
              Refunds
            </Link>
          </nav>
          <span>English · العربية</span>
        </div>
      </div>
    </footer>
  )
}

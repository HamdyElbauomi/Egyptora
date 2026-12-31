import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '@/auth/AuthProvider'
import { Icon, type IconName } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { TermsBanner } from './TermsBanner'
import { VerifyEmailBanner } from './VerifyEmailBanner'

export interface NavItem {
  to: string
  label: string
  icon: IconName
  end?: boolean
}

/** Top bar for signed-in travelers: logo, section tabs and the account menu. */
export function AppShell({ nav, home, children, wide = false }: { nav: NavItem[]; home: string; children?: ReactNode; wide?: boolean }) {
  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-20 border-b border-line bg-canvas/95 backdrop-blur print:hidden">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-12 lg:h-[72px] lg:flex-nowrap lg:py-0">
          <Logo size="sm" to={home} />
          <nav aria-label="Main" className="order-3 -mx-1 flex w-full gap-1 overflow-x-auto px-1 lg:order-none lg:mx-auto lg:w-auto">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-sm transition-colors ${
                    isActive ? 'bg-muted font-semibold text-ink' : 'text-ink-2 hover:text-ink'
                  }`
                }
              >
                <Icon name={item.icon} size={18} />
                {item.label}
              </NavLink>
            ))}
          </nav>
          <AccountMenu />
        </div>
      </header>
      <VerifyEmailBanner />
      <TermsBanner />
      {children ?? (
        <main className={wide ? '' : 'mx-auto max-w-[1440px] px-4 py-8 sm:px-12 lg:py-10'}>
          <Outlet />
        </main>
      )}
    </div>
  )
}

function AccountMenu() {
  const { user, session, signOut, signOutEverywhere } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !ref.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  const name = user?.name ?? '…'
  const initials = name
    .split(/\s+/)
    .map((w) => w.charAt(0))
    .join('')
    .slice(0, 2)
    .toUpperCase()

  return (
    <div ref={ref} className="relative ml-auto flex items-center gap-4 lg:ml-0">
      <span className="hidden items-center gap-1 text-sm font-semibold text-ink-2 sm:flex">
        <Icon name="globe" size={18} /> EN
      </span>
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="Account"
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-3 rounded-full text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-terracotta"
      >
        <span className="grid size-10 place-items-center rounded-full bg-nile-soft text-sm font-semibold text-nile-strong">{initials || '?'}</span>
        <span className="hidden leading-tight md:block">
          <span className="block max-w-36 truncate text-sm font-semibold">{name}</span>
          <span className="block text-xs text-ink-4 capitalize">{session?.role}</span>
        </span>
      </button>
      {open && (
        <div role="menu" className="absolute top-full right-0 z-30 mt-2 w-64 rounded-2xl border border-line bg-card p-2 shadow-float">
          <div className="px-3 py-2.5">
            <p className="truncate font-semibold">{name}</p>
            <p className="truncate text-sm text-ink-3">{user?.email}</p>
          </div>
          {session?.role === 'traveler' && (
            <>
              <MenuLink to="/trips" icon="list" onClick={() => setOpen(false)}>
                My trips
              </MenuLink>
              <MenuLink to="/bookings" icon="bed" onClick={() => setOpen(false)}>
                My bookings
              </MenuLink>
              <MenuLink to="/scans" icon="camera" onClick={() => setOpen(false)}>
                My scans
              </MenuLink>
              <MenuLink to="/account" icon="shield" onClick={() => setOpen(false)}>
                Account &amp; privacy
              </MenuLink>
            </>
          )}
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              signOut()
              navigate('/', { replace: true })
            }}
            className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm font-semibold hover:bg-muted"
          >
            <Icon name="arrowL" size={18} />
            Sign out
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              void signOutEverywhere().then(() => navigate('/', { replace: true }))
            }}
            className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm text-ink-2 hover:bg-muted"
          >
            <Icon name="shield" size={18} />
            Sign out on all devices
          </button>
        </div>
      )}
    </div>
  )
}

function MenuLink({ to, icon, onClick, children }: { to: string; icon: IconName; onClick: () => void; children: ReactNode }) {
  return (
    <Link to={to} role="menuitem" onClick={onClick} className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-semibold hover:bg-muted">
      <Icon name={icon} size={18} />
      {children}
    </Link>
  )
}

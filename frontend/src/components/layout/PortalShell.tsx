import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { Icon, type IconName } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { TermsBanner } from './TermsBanner'
import { VerifyEmailBanner } from './VerifyEmailBanner'

export interface PortalNavItem {
  to: string
  label: string
  icon: IconName
  end?: boolean
  badge?: number
}

interface Props {
  home: string
  /** "Partner portal" or "Admin console" */
  label: string
  nav: PortalNavItem[]
  user: { initials: string; name: string; caption: string }
  onSignOut: () => void
  children: ReactNode
}

/** The company portal and admin console frame: dark sidebar on desktop, dark top bar with tabs on phones. */
export function PortalShell({ home, label, nav, user, onSignOut, children }: Props) {
  return (
    <div className="min-h-dvh lg:flex">
      <aside className="sticky top-0 hidden h-dvh w-[264px] shrink-0 flex-col bg-inverse px-6 py-8 text-on-dark lg:flex print:hidden">
        <Logo size="sm" tone="light" to={home} />
        <p className="eyebrow mt-2 text-sand">{label}</p>
        <nav aria-label={label} className="mt-8 flex flex-col gap-1">
          {nav.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-3 text-sm transition-colors ${
                  isActive ? 'bg-white/8 font-semibold text-on-dark' : 'text-on-dark-muted hover:bg-white/5 hover:text-on-dark'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon name={n.icon} size={20} className={isActive ? 'text-sand' : ''} />
                  <span className="flex-1">{n.label}</span>
                  {n.badge ? (
                    <span className="grid min-w-6 place-items-center rounded-full bg-terracotta px-1.5 py-0.5 text-xs text-on-dark">{n.badge}</span>
                  ) : null}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto flex items-center gap-3 rounded-xl border border-line-inverse p-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-full bg-nile-soft text-sm font-semibold text-nile-strong">{user.initials}</span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">{user.name}</p>
            <p className="truncate text-xs text-on-dark-muted">{user.caption}</p>
          </div>
          <button type="button" onClick={onSignOut} aria-label="Sign out" className="rounded-lg p-2 text-on-dark-muted hover:bg-white/10 hover:text-on-dark">
            <Icon name="arrowL" size={18} />
          </button>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 bg-inverse px-4 py-3 text-on-dark lg:hidden print:hidden">
          <div className="flex items-center justify-between">
            <Logo size="sm" tone="light" to={home} />
            <button type="button" onClick={onSignOut} className="text-sm font-semibold text-on-dark-muted">
              Sign out
            </button>
          </div>
          <nav aria-label={label} className="-mx-1 mt-3 flex gap-1 overflow-x-auto px-1">
            {nav.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.end}
                className={({ isActive }) =>
                  `shrink-0 rounded-full px-3.5 py-1.5 text-sm font-semibold ${isActive ? 'bg-white/15 text-on-dark' : 'text-on-dark-muted'}`
                }
              >
                {n.label}
              </NavLink>
            ))}
          </nav>
        </header>
        <VerifyEmailBanner />
        <TermsBanner />
        <main className="mx-auto max-w-[1280px] px-4 py-7 sm:px-10 lg:py-8">{children}</main>
      </div>
    </div>
  )
}

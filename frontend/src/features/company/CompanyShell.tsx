import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useMyCompany } from '@/api/company'
import { useAuth } from '@/auth/AuthProvider'
import { Button } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { PortalShell, type PortalNavItem } from '@/components/layout/PortalShell'
import { PageLoader } from '@/components/ui/Spinner'
import { initials } from '@/lib/format'
import { PendingPage } from './PendingPage'

const NAV: PortalNavItem[] = [
  { to: '/company', label: 'Dashboard', icon: 'chart', end: true },
  { to: '/company/offers', label: 'My offers', icon: 'bed', end: true },
  { to: '/company/offers/new', label: 'Add offer', icon: 'plus' },
  { to: '/company/profile', label: 'Company profile', icon: 'briefcase' },
]

const STATUS: Record<string, { label: string; tone: string }> = {
  approved: { label: 'Verified', tone: 'bg-nile-soft text-nile-strong' },
  pending: { label: 'In review', tone: 'bg-gold-soft text-warning' },
  rejected: { label: 'Not approved', tone: 'bg-terracotta-soft text-terracotta-strong' },
  suspended: { label: 'Suspended', tone: 'bg-terracotta-soft text-terracotta-strong' },
}

/** The company portal frame: sidebar on desktop, top bar with tabs on phones.
    Until the company is approved, every page except the profile shows the application status. */
export function CompanyShell() {
  const company = useMyCompany()
  const { signOut } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const out = () => {
    signOut()
    navigate('/', { replace: true })
  }

  if (company.isPending) return <PageLoader />
  if (company.isError)
    return <ErrorState title="We couldn’t load your company" action={<Button onClick={() => company.refetch()}>Try again</Button>} />

  const c = company.data
  const approved = c.status === 'approved'

  return (
    <PortalShell
      home="/company"
      label="Partner portal"
      nav={NAV}
      user={{ initials: initials(c.name), name: c.name, caption: `Partner · ${(STATUS[c.status] ?? STATUS.pending).label}` }}
      onSignOut={out}
    >
      {approved || pathname.startsWith('/company/profile') ? <Outlet context={c} /> : <PendingPage company={c} />}
    </PortalShell>
  )
}

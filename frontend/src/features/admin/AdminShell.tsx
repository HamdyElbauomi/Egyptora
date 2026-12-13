import { Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '@/auth/AuthProvider'
import { PortalShell, type PortalNavItem } from '@/components/layout/PortalShell'
import { initials } from '@/lib/format'

const NAV: PortalNavItem[] = [
  { to: '/admin', label: 'Overview', icon: 'chart', end: true },
  { to: '/admin/companies', label: 'Companies', icon: 'shield' },
  { to: '/admin/bookings', label: 'Bookings', icon: 'cal' },
  { to: '/admin/hotels', label: 'Hotels & offers', icon: 'bed' },
  { to: '/admin/places', label: 'Places & monuments', icon: 'history' },
  { to: '/admin/catalog', label: 'Catalog', icon: 'list' },
  { to: '/admin/ready-trips', label: 'Ready-made trips', icon: 'bookmark' },
  { to: '/admin/ai', label: 'AI quality', icon: 'spark' },
  { to: '/admin/activity', label: 'Activity log', icon: 'clock' },
]

/** Admin frame: the shared dark sidebar with the console's sections. */
export function AdminShell() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const name = user?.name ?? 'Admin'
  return (
    <PortalShell
      home="/admin"
      label="Admin console"
      nav={NAV}
      user={{ initials: initials(name), name, caption: 'Egyptora team' }}
      onSignOut={() => {
        signOut()
        navigate('/', { replace: true })
      }}
    >
      <Outlet />
    </PortalShell>
  )
}

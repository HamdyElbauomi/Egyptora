import { useMatch } from 'react-router-dom'
import { AppShell, type NavItem } from './AppShell'

const NAV: NavItem[] = [
  { to: '/trips', label: 'My trips', icon: 'menu' },
  { to: '/plan', label: 'Plan a trip', icon: 'spark' },
  { to: '/hotels', label: 'Hotels', icon: 'bed' },
  { to: '/scan', label: 'Scan', icon: 'camera' },
]

/** The traveler's top bar. Screens inside a trip add their own trip tabs under it. */
export function TravelerShell() {
  // the scan screen and trip pages run edge to edge and handle their own padding
  const inTrip = useMatch('/trips/:tripId/*')
  const onScan = useMatch('/scan')
  const onHotels = useMatch('/hotels/*')
  const onPlace = useMatch('/places/:placeId')
  const wide = Boolean(inTrip || onScan || onHotels || onPlace)
  return <AppShell nav={NAV} home="/trips" wide={wide} />
}

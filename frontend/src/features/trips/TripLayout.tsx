import { Link, NavLink, Outlet, useMatch, useOutletContext, useParams } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { useTrip, type Trip } from '@/api/queries'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon, type IconName } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { formatDateRange, plural } from '@/lib/format'
import { route } from './tripMath'

/** Loads the trip once for its tabs (itinerary, hotels, chat, scan, summary) and draws the trip header. */
export function TripLayout() {
  const id = Number(useParams().tripId)
  const trip = useTrip(id)
  const onItinerary = Boolean(useMatch('/trips/:tripId'))

  if (trip.isPending) return <PageLoader label="Loading your trip…" />
  if (trip.isError) {
    const missing = trip.error instanceof ApiError && (trip.error.status === 404 || trip.error.status === 422)
    return (
      <div className="px-4 py-16">
        <ErrorState
          title={missing ? 'Trip not found' : 'We couldn’t load this trip'}
          action={missing ? <ButtonLink to="/trips">Back to my trips</ButtonLink> : <Button onClick={() => trip.refetch()}>Try again</Button>}
        >
          {missing ? 'It may have been deleted, or it belongs to another account.' : trip.error.message}
        </ErrorState>
      </div>
    )
  }
  return (
    <>
      <TripHeader trip={trip.data} full={onItinerary} />
      <Outlet context={trip.data satisfies Trip} />
    </>
  )
}

const TABS = [
  { to: '', label: 'Itinerary', end: true },
  { to: 'hotels', label: 'Hotels' },
  { to: 'chat', label: 'Chat' },
  { to: 'scan', label: 'Scan' },
  { to: 'summary', label: 'Summary' },
]

/** Breadcrumb, title, facts and actions on the itinerary; a compact title with a back arrow on the other tabs. */
function TripHeader({ trip, full }: { trip: Trip; full: boolean }) {
  const dates = formatDateRange(trip.start_date, trip.end_date)
  const facts: { icon: IconName; text: string }[] = [
    ...(dates ? [{ icon: 'cal' as const, text: dates }] : []),
    { icon: 'clock', text: plural(trip.days, 'day') },
    { icon: 'user', text: plural(trip.travelers, 'traveler') },
    { icon: 'pin', text: route(trip.itinerary) },
  ]
  return (
    <div className="border-b border-line print:hidden">
      <div className="mx-auto max-w-[1440px] px-4 sm:px-12 lg:px-16">
        {full ? (
          <>
            <nav aria-label="Breadcrumb" className="pt-8 text-sm text-ink-3">
              <Link to="/trips" className="hover:text-ink">
                My trips
              </Link>
              <span className="mx-2">/</span>
              <span className="text-ink">{trip.title}</span>
            </nav>
            <div className="mt-5 flex flex-wrap items-end justify-between gap-6">
              <div className="min-w-0">
                <h1 className="font-display text-[40px] leading-[1.1] sm:text-[52px]">{trip.title}</h1>
                <ul className="mt-4 flex flex-wrap gap-2">
                  {facts.map((f) => (
                    <li key={f.text} className="flex items-center gap-2 rounded-full border border-line bg-card px-4 py-2 text-sm">
                      <Icon name={f.icon} size={16} />
                      {f.text}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="flex flex-wrap gap-2.5">
                <ButtonLink to={`/trips/${trip.id}/summary#share`} variant="outline" icon="share">
                  Share
                </ButtonLink>
                <ButtonLink to={`/trips/${trip.id}/summary`} variant="outline" icon="file">
                  Summary
                </ButtonLink>
                <ButtonLink to={`/trips/${trip.id}/chat`} variant="accent" icon="chat">
                  Change by chatting
                </ButtonLink>
              </div>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-4 pt-7">
            <Link to={`/trips/${trip.id}`} aria-label="Back to the itinerary" className="text-ink-2 hover:text-ink">
              <Icon name="arrowL" size={22} />
            </Link>
            <h1 className="truncate font-display text-[32px] leading-tight">{trip.title}</h1>
          </div>
        )}
        <nav aria-label="Trip" className="-mb-px mt-6 flex gap-7 overflow-x-auto">
          {TABS.map((t) => (
            <NavLink
              key={t.label}
              to={t.to ? `/trips/${trip.id}/${t.to}` : `/trips/${trip.id}`}
              end={t.end}
              className={({ isActive }) =>
                `shrink-0 border-b-2 pb-3 text-[15px] transition-colors ${isActive ? 'border-ink font-semibold text-ink' : 'border-transparent text-ink-2 hover:text-ink'}`
              }
            >
              {t.label}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  )
}

// oxlint-disable-next-line react/only-export-components
export function useCurrentTrip(): Trip {
  return useOutletContext<Trip>()
}

/** The trip when the screen is opened inside one (/trips/:id/scan), otherwise undefined (/scan). */
// oxlint-disable-next-line react/only-export-components
export function useOptionalTrip(): Trip | undefined {
  return useOutletContext<Trip | undefined>()
}

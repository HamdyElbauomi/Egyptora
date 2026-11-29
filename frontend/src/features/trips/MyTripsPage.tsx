import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMyTrips, type TripCard } from '@/api/queries'
import { useAuth } from '@/auth/AuthProvider'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { formatDateRange, formatEgp, plural } from '@/lib/format'
import { cityPhoto } from '@/lib/photos'

type Filter = 'all' | 'upcoming' | 'drafts' | 'past'

function addDays(date: string, days: number): string {
  const d = new Date(`${date}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

/** upcoming: dated and not over · past: dated and over · draft: no dates yet */
function kindOf(trip: TripCard, today: string): Exclude<Filter, 'all'> {
  if (!trip.start_date) return 'drafts'
  return addDays(trip.start_date, trip.days - 1) < today ? 'past' : 'upcoming'
}

/** T13 · Every plan the traveler made, as photo cards, with filters. */
export function MyTripsPage() {
  const trips = useMyTrips()
  const { user } = useAuth()
  const [filter, setFilter] = useState<Filter>('all')
  const [today] = useState(() => new Date().toISOString().slice(0, 10))
  const list = trips.data ?? []
  const counts = { all: list.length, upcoming: 0, drafts: 0, past: 0 }
  for (const t of list) counts[kindOf(t, today)]++
  const shown = filter === 'all' ? list : list.filter((t) => kindOf(t, today) === filter)
  const first = user?.name?.split(' ')[0]

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>{first ? `${first}’s journeys` : 'Your journeys'}</Eyebrow>
          <h1 className="mt-4 font-display text-[48px] leading-tight sm:text-[64px]">My trips</h1>
          <p className="mt-2 text-[17px] text-ink-2">Every plan you’ve made. Open one to see it day by day.</p>
        </div>
        <ButtonLink to="/plan/interests" variant="accent" size="lg" icon="plus">
          Plan a new trip
        </ButtonLink>
      </div>

      {list.length > 0 && (
        <div className="mt-6 flex flex-wrap gap-2">
          {(['all', 'upcoming', 'drafts', 'past'] as const).map((f) => (
            <button
              key={f}
              type="button"
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
              className={`rounded-full border px-4 py-2 text-sm capitalize ${filter === f ? 'border-inverse bg-inverse text-on-dark' : 'border-line-strong bg-card hover:border-line-muted'}`}
            >
              {f} · {counts[f]}
            </button>
          ))}
        </div>
      )}

      <div className="mt-6">
        {trips.isPending ? (
          <PageLoader label="Loading your trips…" />
        ) : trips.isError ? (
          <ErrorState title="We couldn’t load your trips" action={<Button onClick={() => trips.refetch()}>Try again</Button>}>
            {trips.error.message}
          </ErrorState>
        ) : list.length === 0 ? (
          <EmptyTrips />
        ) : (
          <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {shown.map((trip) => (
              <li key={trip.id}>
                <TripCardLink trip={trip} kind={kindOf(trip, today)} />
              </li>
            ))}
            <li>
              <Link
                to="/plan/interests"
                className="flex h-full min-h-[300px] flex-col items-center justify-center rounded-[20px] border-[1.5px] border-dashed border-line-strong p-8 text-center hover:border-terracotta"
              >
                <span className="grid size-14 place-items-center rounded-full bg-terracotta-soft text-terracotta">
                  <Icon name="plus" size={24} />
                </span>
                <span className="mt-5 font-display text-2xl">Plan a new trip</span>
                <span className="mt-2 text-sm text-ink-2">Four quick questions, then a full plan.</span>
              </Link>
            </li>
          </ul>
        )}
      </div>
    </>
  )
}

const KIND_LABEL = { upcoming: 'Upcoming', drafts: 'Draft', past: 'Past' }

function TripCardLink({ trip, kind }: { trip: TripCard; kind: Exclude<Filter, 'all'> }) {
  const over = trip.budget_total !== null && trip.total_cost > trip.budget_total
  const end = trip.start_date ? addDays(trip.start_date, trip.days - 1) : null
  const when = trip.start_date ? formatDateRange(trip.start_date, end) : 'No dates yet'
  return (
    <Link to={`/trips/${trip.id}`} className="group flex h-full flex-col overflow-hidden rounded-[20px] border border-line bg-card shadow-card">
      <img
        src={cityPhoto(trip.cities[1] ?? trip.cities[0])}
        alt=""
        className="h-[200px] w-full object-cover transition-transform duration-500 group-hover:scale-[1.02]"
      />
      <div className="flex flex-1 flex-col p-6">
        <p className="eyebrow text-terracotta">
          {KIND_LABEL[kind]} · {when}
        </p>
        <h2 className="mt-3 font-display text-2xl leading-tight">{trip.title}</h2>
        <p className="mt-2 text-sm text-ink-2">{[plural(trip.days, 'day'), trip.cities.join(', '), plural(trip.travelers, 'traveler')].join(' · ')}</p>
        <div className="mt-auto flex items-end justify-between pt-5">
          <div>
            <p className="text-xs text-ink-3">{over ? 'Over budget' : 'From'}</p>
            <p className={`text-lg font-medium ${over ? 'text-terracotta' : ''}`}>{formatEgp(trip.total_cost)}</p>
          </div>
          <span className="flex items-center gap-1.5 rounded-full border border-line-strong px-4 py-2 text-sm group-hover:border-line-muted">
            View plan <Icon name="arrowR" size={15} />
          </span>
        </div>
      </div>
    </Link>
  )
}

function EmptyTrips() {
  return (
    <div className="flex flex-col items-center rounded-[22px] border border-dashed border-line-strong bg-raised px-6 py-16 text-center">
      <span className="grid size-14 place-items-center rounded-2xl bg-terracotta-soft text-terracotta">
        <Icon name="spark" size={26} />
      </span>
      <h2 className="mt-5 font-display text-[28px]">No trips yet</h2>
      <p className="mt-2 max-w-sm text-[15px] text-ink-2">Answer four quick questions and we’ll suggest a day-by-day plan in about a minute.</p>
      <ButtonLink to="/plan/interests" icon="arrowR" className="mt-6">
        Start planning
      </ButtonLink>
    </div>
  )
}

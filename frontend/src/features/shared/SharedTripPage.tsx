import { useEffect, useRef } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useCopySharedTrip, useSharedTrip, type SharedTrip, type TripDay } from '@/api/queries'
import { useAuth } from '@/auth/AuthProvider'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { PublicFooter, PublicNav } from '@/components/layout/PublicNav'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { formatDateRange, formatEgp, formatTime, plural } from '@/lib/format'
import { NILE_PHOTO, placePhoto } from '@/lib/photos'
import { itemTitle } from '../trips/tripMath'

const dayDate = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'long', timeZone: 'UTC' })

/** T15 · Public, read-only view of a shared trip, with "Copy to my trips". No account needed to look. */
export function SharedTripPage() {
  const token = useParams().token ?? ''
  const trip = useSharedTrip(token)

  return (
    <div className="min-h-dvh bg-canvas">
      <PublicNav />
      <main className="mx-auto max-w-[1440px] px-4 py-8 sm:px-12 lg:px-16">
        {trip.isPending ? (
          <PageLoader label="Loading the trip…" />
        ) : trip.isError ? (
          <div className="py-16">
            <ErrorState title="This link doesn’t work any more" action={<ButtonLink to="/">Go to Egyptora</ButtonLink>}>
              The trip may have been unshared by its owner.
            </ErrorState>
          </div>
        ) : (
          <Shared trip={trip.data} token={token} />
        )}
      </main>
      <PublicFooter />
    </div>
  )
}

function Shared({ trip, token }: { trip: SharedTrip; token: string }) {
  const dates = formatDateRange(trip.start_date, trip.end_date)
  const cities = trip.cities.map((c) => c.name).join(', ')
  return (
    <>
      <section
        className="flex min-h-[260px] flex-col justify-end rounded-[28px] bg-cover bg-center p-8 sm:min-h-[320px] sm:p-12"
        style={{ backgroundImage: `linear-gradient(90deg, rgba(23,18,13,.7), rgba(23,18,13,0) 70%), url("${NILE_PHOTO}")` }}
      >
        <div className="flex gap-2 text-xs">
          <span className="rounded-full bg-inverse px-2.5 py-1 text-on-dark">View only</span>
          <span className="rounded-full bg-gold-soft px-2.5 py-1 text-ink">{token === 'sample' ? 'Sample trip' : 'Shared trip'}</span>
        </div>
        <h1 className="mt-4 font-display text-[44px] leading-tight text-on-dark sm:text-[64px]">{trip.title}</h1>
        <p className="mt-2 text-on-dark-muted">{[dates, plural(trip.days, 'day'), cities].filter(Boolean).join(' · ')}</p>
      </section>

      <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-10">
          {trip.itinerary.map((day, n) => (
            <SharedDay key={day.id} day={day} arrives={n > 0 && trip.itinerary[n - 1].city_id !== day.city_id} />
          ))}
        </div>
        <aside>
          <CopyCard trip={trip} token={token} />
        </aside>
      </div>
    </>
  )
}

/** `arrives`: the day starts in another city. Notes are private, so a drive says only where it goes. */
function SharedDay({ day, arrives }: { day: TripDay; arrives: boolean }) {
  const travel = day.items.filter((i) => i.type === 'transport')
  // Lunch and drives have no photo of their own: drives are a line of text, lunch is left out
  const stops = day.items.filter((i) => i.type !== 'transport' && (i.place_id || i.type !== 'meal'))
  const date = day.date ? dayDate.format(new Date(`${day.date}T00:00:00Z`)) : null
  return (
    <section>
      <p className="eyebrow text-terracotta">
        Day {day.day_number}
        {date && ` · ${date}`}
      </p>
      <h2 className="mt-2 font-display text-[32px] leading-tight">{day.title || day.city_name}</h2>
      {travel.map((item) => (
        <p key={item.id} className="mt-2 text-sm text-ink-2">
          {[formatTime(item.start_time), arrives ? `Travel to ${day.city_name}` : 'Drive'].filter(Boolean).join(' · ')}
        </p>
      ))}
      {day.items.length === 0 ? (
        <p className="mt-4 text-ink-3">A free day.</p>
      ) : (
        <ul className="mt-4 grid gap-4 sm:grid-cols-3">
          {stops.map((item) => (
            <li key={item.id}>
              <img src={placePhoto(itemTitle(item), day.city_name, item.place_image_url)} alt="" className="aspect-[1.9] w-full rounded-2xl object-cover" />
              <p className="mt-2.5 text-xs text-ink-3">{formatTime(item.start_time)}</p>
              <p className="mt-1 font-medium">{itemTitle(item)}</p>
            </li>
          ))}
        </ul>
      )}
      {day.hotel && <p className="mt-4 text-sm text-ink-2">Night at {day.hotel.hotel_name}</p>}
    </section>
  )
}

/** Copies the trip into the traveler's account; asks to sign in first and finishes the copy on return. */
function CopyCard({ trip, token }: { trip: SharedTrip; token: string }) {
  const { session } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const [params] = useSearchParams()
  const copy = useCopySharedTrip(token)
  const started = useRef(false)
  const isTraveler = session?.role === 'traveler'

  const run = () =>
    copy.mutate(undefined, {
      onSuccess: (copied) => {
        toast('Copied to your trips')
        navigate(`/trips/${copied.id}`, { state: { fresh: true } })
      },
      onError: (err) => toast(err.message, 'error'),
    })

  useEffect(() => {
    if (params.get('copy') === '1' && isTraveler && !started.current) {
      started.current = true
      run()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isTraveler])

  return (
    <section className="sticky top-6 rounded-[24px] bg-inverse p-8 text-on-dark">
      <Eyebrow tone="light">Like this trip?</Eyebrow>
      <h2 className="mt-5 font-display text-[44px] leading-[1.1]">
        Make it
        <br />
        <em className="text-sand">your own.</em>
      </h2>
      <p className="mt-4 text-sm text-on-dark-muted">Copy it to your trips, then change anything by chatting — dates, hotels or budget.</p>
      {isTraveler ? (
        <Button variant="accent" size="lg" icon="plus" loading={copy.isPending} onClick={run} className="mt-6 w-full">
          Copy to my trips
        </Button>
      ) : session ? (
        <p className="mt-6 rounded-xl bg-white/10 px-4 py-3 text-sm">Sign in with a traveler account to copy trips.</p>
      ) : (
        <ButtonLink to={`/sign-in?next=${encodeURIComponent(`/shared/${token}?copy=1`)}`} variant="accent" size="lg" icon="plus" className="mt-6 w-full">
          Copy to my trips
        </ButtonLink>
      )}
      <div className="mt-6 flex items-center justify-between border-t border-line-inverse pt-5 text-sm">
        <span className="text-on-dark-muted">Estimated per person</span>
        <span className="font-semibold">{formatEgp(trip.total_cost)}</span>
      </div>
    </section>
  )
}

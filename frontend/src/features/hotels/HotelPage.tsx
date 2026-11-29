import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { useHotel } from '@/api/hotels'
import { useHotelOffers, type HotelOffer } from '@/api/queries'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon, type IconName } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { formatEgp, initials, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { BookDialog } from '../bookings/BookDialog'
import { useOptionalTrip } from '../trips/TripLayout'
import { ChooseNights } from './HotelsPage'

const BOARD: Record<string, string> = { room_only: 'Room only', breakfast: 'Breakfast', half_board: 'Half board', all_inclusive: 'All inclusive' }
const AMENITY_ICON: Record<string, IconName> = { pool: 'waves', breakfast: 'food', restaurant: 'food', wifi: 'globe', spa: 'leaf', gym: 'zap', parking: 'bus' }

/** T10 · One hotel and every company's offer for it: book an offer, or use it for the trip's nights. */
export function HotelPage() {
  const id = Number(useParams().hotelId)
  const trip = useOptionalTrip()
  const hotel = useHotel(id)
  const [sort, setSort] = useState<'best_value' | 'lowest'>('best_value')
  const offers = useHotelOffers(Number.isFinite(id) ? id : undefined, sort)
  const [booking, setBooking] = useState<HotelOffer | null>(null)
  const [choosing, setChoosing] = useState<HotelOffer | null>(null)
  const back = trip ? `/trips/${trip.id}/hotels` : '/hotels'

  if (hotel.isPending) return <PageLoader label="Loading the hotel…" />
  if (hotel.isError) {
    const missing = hotel.error instanceof ApiError && hotel.error.status === 404
    return (
      <div className="px-4 py-16">
        <ErrorState title={missing ? 'Hotel not found' : 'We couldn’t load this hotel'} action={<ButtonLink to={back}>Back to hotels</ButtonLink>} />
      </div>
    )
  }
  const h = hotel.data
  const list = offers.data?.offers ?? []
  const inTripCity = trip?.itinerary.some((d) => d.city_id === h.city_id)

  return (
    <div className="mx-auto grid max-w-[1440px] grid-cols-[minmax(0,1fr)] gap-10 px-4 py-10 sm:px-12 lg:grid-cols-[520px_minmax(0,1fr)] lg:gap-12 lg:px-24">
      <div>
        <Link to={back} className="flex items-center gap-2 text-sm text-ink-2 hover:text-ink">
          <Icon name="arrowL" size={18} /> Back to results
        </Link>
        <img src={hotelPhoto(h.id, h.image_url)} alt="" className="arch mt-4 h-[320px] w-full object-cover sm:h-[340px]" />
        {h.stars ? <p className="mt-4 text-sm tracking-wider text-gold">{'★'.repeat(h.stars)}</p> : null}
        <h1 className="mt-2 font-display text-[44px] leading-[1.08] sm:text-[60px]">{h.name}</h1>
        <p className="mt-3 flex items-center gap-1.5 text-sm text-ink-2">
          <Icon name="pin" size={15} /> {[h.city_name, h.address].filter(Boolean).join(' · ')}
        </p>
        {h.description && <p className="mt-3 text-[17px] text-ink-2">{h.description}</p>}
        {h.amenities.length > 0 && (
          <ul className="mt-4 flex flex-wrap gap-2">
            {h.amenities.map((a) => (
              <li key={a} className="flex items-center gap-2 rounded-full border border-line-strong bg-card px-3.5 py-2 text-sm capitalize">
                <Icon name={AMENITY_ICON[a.toLowerCase()] ?? 'check'} size={15} />
                {a}
              </li>
            ))}
          </ul>
        )}
      </div>

      <section className="lg:pt-10">
        <Eyebrow>Same hotel, different companies</Eyebrow>
        <div className="mt-4 flex flex-wrap items-end justify-between gap-3">
          <h2 className="font-display text-[32px] leading-tight">{plural(list.length, 'offer')} for this hotel</h2>
          <div className="inline-flex rounded-full bg-muted p-1 text-sm">
            {(
              [
                ['best_value', 'Best value'],
                ['lowest', 'Lowest price'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                aria-pressed={sort === key}
                onClick={() => setSort(key)}
                className={`rounded-full px-3.5 py-1.5 ${sort === key ? 'bg-card font-medium shadow-sm' : 'text-ink-2'}`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        {trip && !inTripCity && (
          <p className="mt-4 rounded-xl bg-gold-soft px-4 py-3 text-sm">This hotel isn’t in one of your trip’s cities. You can still book it.</p>
        )}

        {offers.isPending ? (
          <PageLoader />
        ) : offers.isError ? (
          <ErrorState title="We couldn’t load the offers" action={<Button onClick={() => offers.refetch()}>Try again</Button>} />
        ) : list.length === 0 ? (
          <p className="mt-6 rounded-[20px] border border-dashed border-line-strong p-10 text-center text-ink-2">No company sells rooms here right now.</p>
        ) : (
          <ul className="mt-6 space-y-3">
            {list.map((o, i) => {
              const inTrip = trip?.itinerary.some((d) => d.hotel?.offer_id === o.offer_id)
              return (
                <li
                  key={o.offer_id}
                  className={`flex flex-wrap items-center gap-4 rounded-[20px] border bg-card p-4 sm:flex-nowrap sm:p-5 ${i === 0 ? 'border-terracotta' : 'border-line'}`}
                >
                  <span className="grid size-12 shrink-0 place-items-center rounded-full bg-muted text-sm font-medium">{initials(o.company.name)}</span>
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2 font-medium">
                      <Link to={`/companies/${o.company.id}`} className="hover:text-terracotta">
                        {o.company.name}
                      </Link>
                      <span className="rounded-full bg-nile-soft px-2 py-0.5 text-xs font-normal text-nile-strong">Verified</span>
                      {o.is_best_value && (
                        <span className="rounded-full bg-terracotta-soft px-2 py-0.5 text-xs font-normal text-terracotta-strong">Best value</span>
                      )}
                      {o.is_lowest && <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-normal">Lowest</span>}
                    </p>
                    <p className="mt-1 truncate text-sm text-ink-2">
                      {[
                        o.company.trust_score ? `★ ${o.company.trust_score.toFixed(1)} · ${plural(o.company.reviews_count, 'review')}` : null,
                        o.room_type,
                        BOARD[o.board],
                        o.free_cancellation ? 'Free cancellation' : 'Non-refundable',
                        o.airport_pickup && 'Airport pickup',
                      ]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                  </div>
                  <p className="shrink-0 text-right">
                    <span className="block font-display text-[26px] leading-none">{formatEgp(o.price_per_night)}</span>
                    <span className="text-xs text-ink-3">per night</span>
                  </p>
                  <div className="flex shrink-0 gap-2">
                    {trip && inTripCity && !inTrip && (
                      <Button variant="outline" size="sm" onClick={() => setChoosing(o)}>
                        Use in trip
                      </Button>
                    )}
                    {inTrip && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-nile-soft px-3 py-1.5 text-xs font-medium text-nile-strong">
                        <Icon name="check" size={14} /> In your trip
                      </span>
                    )}
                    <Button size="sm" variant={i === 0 ? 'primary' : 'outline'} onClick={() => setBooking(o)}>
                      Book
                    </Button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
        <p className="mt-5 text-xs text-ink-4">The company confirms the room first; you pay after it does. Prices are per room, per night.</p>
      </section>

      <BookDialog hotel={h} offer={booking} trip={trip} onClose={() => setBooking(null)} />
      {trip && (
        <ChooseNights
          trip={trip}
          choice={choosing ? { hotel: { ...h, min_price: null, offers_count: list.length }, offer: choosing } : null}
          onClose={() => setChoosing(null)}
        />
      )}
    </div>
  )
}

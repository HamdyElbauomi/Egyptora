import { useState } from 'react'
import type { Trip, TripDay } from '@/api/queries'
import { Button, ButtonLink } from '@/components/ui/Button'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon } from '@/components/ui/Icon'
import { formatEgp, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { useKeepVisible } from '@/lib/useKeepVisible'
import { HotelDialog } from '../trips/edit/HotelDialog'
import { hotelIncludes, sameHotelNights } from '../trips/tripMath'

const shortDay = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' })
const dateOf = (day: TripDay) => (day.date ? shortDay.format(new Date(`${day.date}T00:00:00Z`)) : null)

/** "Where you sleep": a button per day of the trip; the chosen day shows the hotel suggested for that night. */
export function TripNights({ trip, day, onSelect }: { trip: Trip; day: TripDay; onSelect: (day: TripDay) => void }) {
  const [changing, setChanging] = useState<TripDay | null>(null)
  const row = useKeepVisible<HTMLElement>(day.id)
  const missing = trip.itinerary.filter((d) => !d.hotel).length
  return (
    <section aria-label="Where you sleep" className="mx-auto max-w-[1440px] px-4 pt-10 pb-12 sm:px-12 lg:px-24">
      <Eyebrow>Your hotels</Eyebrow>
      <div className="mt-3 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <h2 className="font-display text-[32px] leading-tight sm:text-[40px]">Where you sleep each night</h2>
        <p className="pb-1.5 text-sm text-ink-2">
          {missing ? `${plural(missing, 'night')} without a hotel yet` : 'Pick a day to see the hotel suggested for that night.'}
        </p>
      </div>

      <nav ref={row} aria-label="Nights" className="-mx-4 mt-6 flex gap-2.5 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0">
        {trip.itinerary.map((d) => {
          const active = d.id === day.id
          return (
            <button
              key={d.id}
              type="button"
              aria-current={active ? 'true' : undefined}
              onClick={() => onSelect(d)}
              className={`w-[150px] shrink-0 rounded-2xl border px-4 py-3 text-left transition-colors ${
                active ? 'border-inverse bg-inverse text-on-dark' : 'border-line bg-card hover:border-line-muted'
              }`}
            >
              <span className="flex items-center justify-between gap-2">
                <span className="font-display text-xl">Day {d.day_number}</span>
                {!d.hotel && <Icon name="alert" size={16} className={active ? 'text-gold-light' : 'text-terracotta'} />}
              </span>
              <span className="mt-0.5 block truncate text-sm">{d.city_name}</span>
              {d.date && <span className={`block text-xs ${active ? 'text-on-dark-muted' : 'text-ink-3'}`}>{dateOf(d)}</span>}
            </button>
          )
        })}
      </nav>

      <Night trip={trip} day={day} onChange={() => setChanging(day)} />
      <HotelDialog trip={trip} day={changing} onClose={() => setChanging(null)} />
    </section>
  )
}

function Night({ trip, day, onChange }: { trip: Trip; day: TripDay; onChange: () => void }) {
  const hotel = day.hotel
  if (!hotel)
    return (
      <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-[20px] border border-dashed border-line-strong p-6">
        <p className="flex items-center gap-3 text-ink-2">
          <Icon name="bed" size={22} />
          {day.removed_offer
            ? `The company removed the offer you chose (${day.removed_offer}). Pick another hotel in ${day.city_name}.`
            : `No hotel for this night in ${day.city_name} yet.`}
        </p>
        <Button onClick={onChange}>Choose a hotel</Button>
      </div>
    )

  const nights = sameHotelNights(trip.itinerary, day)
  const first = nights[0]
  const last = nights[nights.length - 1]
  const stay =
    nights.length === 1
      ? 'One night here'
      : `${plural(nights.length, 'night')} here, days ${first.day_number}–${last.day_number}` +
        (day.id === first.id ? '. You check in today.' : '. Same hotel as last night.')
  return (
    <article aria-label={`Hotel for day ${day.day_number}`} className="mt-4 grid overflow-hidden rounded-[20px] border border-line bg-card md:grid-cols-[300px_minmax(0,1fr)_260px]">
      <img src={hotelPhoto(hotel.hotel_id)} alt="" className="h-52 w-full object-cover md:h-full md:min-h-[240px]" />
      <div className="p-6">
        <p className="eyebrow text-terracotta">
          Night {day.day_number} · {[day.city_name, dateOf(day)].filter(Boolean).join(' · ')}
        </p>
        <h3 className="mt-2 font-display text-[28px] leading-tight">{hotel.hotel_name}</h3>
        {hotel.stars ? (
          <p className="mt-1 text-sm tracking-wider text-gold" aria-label={plural(hotel.stars, 'star')}>
            {'★'.repeat(hotel.stars)}
          </p>
        ) : null}
        <p className="mt-3 flex items-start gap-2 text-sm text-ink-2">
          <Icon name="bed" size={17} className="mt-0.5 shrink-0" />
          {stay}
        </p>
        <ul className="mt-3 flex flex-wrap gap-2">
          {hotelIncludes(hotel).map((x) => (
            <li key={x} className="rounded-full bg-muted px-3 py-1 text-sm">
              {x}
            </li>
          ))}
        </ul>
        {!hotel.available ? (
          <p className="mt-3 text-sm font-medium text-terracotta-strong">No longer offered. Pick another hotel for this night.</p>
        ) : hotel.price_changed ? (
          <p className="mt-3 text-sm text-terracotta-strong">
            The company changed the price to {formatEgp(hotel.current_price_per_night)} a night. Your trip still counts the price you chose.
          </p>
        ) : null}
      </div>
      <div className="flex flex-col justify-center gap-3 border-t border-line p-6 md:border-t-0 md:border-l">
        <p>
          <span className="font-display text-[28px]">{formatEgp(hotel.price_per_night)}</span> <span className="text-sm text-ink-3">/ night</span>
          <span className="block text-sm text-ink-2">per room, by {hotel.company_name}</span>
        </p>
        <ButtonLink to={`/trips/${trip.id}/hotels/${hotel.hotel_id}`}>See offers and book</ButtonLink>
        <Button variant="outline" onClick={onChange}>
          Change hotel
        </Button>
      </div>
    </article>
  )
}

import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { TripDay, TripItem } from '@/api/queries'
import { Icon } from '@/components/ui/Icon'
import { formatEgp, formatNumber, formatTime, plural } from '@/lib/format'
import { hotelPhoto, placePhoto } from '@/lib/photos'
import { useKeepVisible } from '@/lib/useKeepVisible'
import { costBreakdown, formatDuration, hasUnpriced, hotelIncludes, itemDuration, itemTitle, stopCount, TYPE_ICON, UNPRICED_NOTE } from './tripMath'

export interface TripViewData {
  title: string
  start_date?: string | null
  end_date?: string | null
  days: number
  total_cost: number
  /** BL-004: the whole group's cost and the rooms the hotel prices assume */
  group_cost?: number
  travelers?: number
  rooms?: number
  budget_total?: number | null
  over_budget?: boolean
  itinerary: TripDay[]
}

interface TripViewProps {
  trip: TripViewData
  /** controlled day; uncontrolled when left out */
  dayNumber?: number
  onDayChange?: (dayNumber: number) => void
  /** editing hooks used by the traveler's own trip page */
  stopActions?: (item: TripItem, day: TripDay, index: number) => ReactNode
  onAddStop?: (day: TripDay) => void
  hotelAction?: (day: TripDay) => ReactNode
  /** where the "Tonight" line at the top of a day leads */
  hotelLink?: (day: TripDay) => string
  /** under the cost card, e.g. the "change anything by asking" box */
  aside?: ReactNode
}

const TYPE_LABEL: Record<string, string> = { visit: 'Sightseeing', meal: 'Food', transport: 'Travel', free_time: 'Free time' }

const weekday = new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
const shortDay = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', timeZone: 'UTC' })

/** The day list, the chosen day's stops and hotel, and the cost card. Used by the trip page and shared trips. */
export function TripView(props: TripViewProps) {
  const { trip, stopActions, onAddStop, hotelAction, hotelLink, aside } = props
  const [ownDay, setOwnDay] = useState(1)
  const selected = props.dayNumber ?? ownDay
  const day = trip.itinerary.find((d) => d.day_number === selected) ?? trip.itinerary[0]
  const selectDay = (n: number) => (props.onDayChange ? props.onDayChange(n) : setOwnDay(n))

  return (
    <div className="grid gap-8 lg:grid-cols-[200px_minmax(0,1fr)] xl:grid-cols-[200px_minmax(0,1fr)_340px]">
      <DayList days={trip.itinerary} current={day?.id} onSelect={selectDay} />
      {day ? <DayPlan day={day} stopActions={stopActions} onAddStop={onAddStop} hotelAction={hotelAction?.(day)} hotelLink={hotelLink?.(day)} /> : <div />}
      <aside className="flex flex-col gap-5 lg:col-span-2 xl:col-span-1">
        <CostCard trip={trip} />
        {aside}
      </aside>
    </div>
  )
}

function DayList({ days, current, onSelect }: { days: TripDay[]; current?: number; onSelect: (n: number) => void }) {
  const row = useKeepVisible<HTMLElement>(current)
  return (
    <nav ref={row} aria-label="Days" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 lg:mx-0 lg:flex-col lg:overflow-visible lg:px-0">
      {days.map((d) => {
        const active = d.id === current
        const travel = d.items.find((i) => i.type === 'transport')
        const name = travel && stopCount(d) === 0 ? `Travel to ${d.city_name}` : d.city_name
        const when = d.date ? shortDay.format(new Date(`${d.date}T00:00:00Z`)) : `Day ${d.day_number}`
        return (
          <button
            key={d.id}
            type="button"
            aria-current={active ? 'true' : undefined}
            onClick={() => onSelect(d.day_number)}
            className={`flex shrink-0 items-center gap-3.5 rounded-xl p-2.5 text-left transition-colors lg:w-full ${
              active ? 'bg-inverse text-on-dark' : 'hover:bg-muted'
            }`}
          >
            <span
              className={`grid size-10 shrink-0 place-items-center rounded-lg font-display text-xl ${active ? 'bg-terracotta text-on-dark' : 'bg-muted text-ink'}`}
            >
              {d.day_number}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-sm font-medium">{name}</span>
              <span className={`block text-xs ${active ? 'text-on-dark-muted' : 'text-ink-4'}`}>
                {when} · {plural(stopCount(d), 'stop')}
              </span>
            </span>
          </button>
        )
      })}
    </nav>
  )
}

function DayPlan({
  day,
  stopActions,
  onAddStop,
  hotelAction,
  hotelLink,
}: {
  day: TripDay
  stopActions?: TripViewProps['stopActions']
  onAddStop?: (day: TripDay) => void
  hotelAction?: ReactNode
  hotelLink?: string
}) {
  const date = day.date ? weekday.format(new Date(`${day.date}T00:00:00Z`)) : null
  return (
    <section aria-label={`Day ${day.day_number}`} className="min-w-0">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow text-terracotta">
            Day {day.day_number}
            {date && ` · ${date}`}
          </p>
          <h2 className="mt-2 font-display text-[32px] leading-tight">{day.title || day.city_name}</h2>
        </div>
        {onAddStop && (
          <button type="button" onClick={() => onAddStop(day)} className="flex items-center gap-2 pb-1.5 text-sm font-medium hover:text-terracotta">
            Add a stop <Icon name="plus" size={18} />
          </button>
        )}
      </div>
      {hotelLink && (
        <Link
          to={hotelLink}
          className="mt-3 inline-flex max-w-full items-center gap-2.5 rounded-full border border-line bg-card py-2 pr-4 pl-3.5 text-sm hover:border-line-muted"
        >
          <Icon name="bed" size={17} className="shrink-0 text-terracotta" />
          <span className="truncate">
            {day.hotel ? (
              <>
                You sleep at <span className="font-medium">{day.hotel.hotel_name}</span>
              </>
            ) : (
              'No hotel for this night yet'
            )}
          </span>
          <Icon name="arrowR" size={15} className="shrink-0 text-ink-3" />
        </Link>
      )}

      {day.items.length === 0 ? (
        <p className="mt-5 rounded-[20px] border border-dashed border-line-strong px-5 py-10 text-center text-[15px] text-ink-3">A free day — nothing planned yet.</p>
      ) : (
        <ol className="mt-5">
          {day.items.map((item, i) => (
            <li key={item.id}>
              {i > 0 && <Connector minutes={item.travel_minutes} />}
              <StopCard item={item} city={day.city_name} actions={stopActions?.(item, day, i)} />
            </li>
          ))}
        </ol>
      )}

      <HotelCard day={day} action={hotelAction} />
    </section>
  )
}

/** The line between two stops, with the drive time when both have coordinates. */
function Connector({ minutes }: { minutes?: number | null }) {
  return (
    <div className="ml-8 flex h-10 items-center gap-2 border-l border-line-strong pl-2 text-xs text-ink-3">
      {minutes ? (
        <>
          <Icon name="bus" size={16} />
          {formatDuration(minutes)} by car
        </>
      ) : null}
    </div>
  )
}

function StopCard({ item, city, actions }: { item: TripItem; city: string; actions?: ReactNode }) {
  const duration = itemDuration(item)
  const photo = item.place_name ? placePhoto(item.place_name, city, item.place_image_url) : null
  return (
    <div className="flex items-center gap-4 rounded-[20px] border border-line bg-card p-3 sm:gap-6 sm:p-3.5">
      <div className="w-14 shrink-0 pl-1 sm:w-16 sm:pl-2">
        <p className="text-[15px] font-medium tabular-nums">{formatTime(item.start_time) || '—'}</p>
        {duration && <p className="mt-0.5 text-xs text-ink-3">{duration}</p>}
      </div>
      {photo ? (
        <img src={photo} alt="" className="size-[76px] shrink-0 rounded-xl object-cover" />
      ) : (
        <span className="grid size-[76px] shrink-0 place-items-center rounded-xl bg-muted text-ink-3">
          <Icon name={TYPE_ICON[item.type] ?? 'pin'} size={26} />
        </span>
      )}
      <div className="min-w-0 flex-1 py-1">
        <p className="eyebrow text-terracotta">{TYPE_LABEL[item.type] ?? 'Stop'}</p>
        <p className="mt-1.5 text-lg leading-snug font-medium">{itemTitle(item)}</p>
        {item.note && item.place_name && <p className="mt-1 line-clamp-2 text-sm text-ink-2">{item.note}</p>}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2 self-stretch py-2 pr-1">
        {item.cost > 0 && <p className="text-sm font-medium tabular-nums">{formatEgp(item.cost)}</p>}
        {actions}
      </div>
    </div>
  )
}

function HotelCard({ day, action }: { day: TripDay; action?: ReactNode }) {
  const hotel = day.hotel
  if (!hotel)
    return (
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-[20px] bg-muted p-5">
        <p className="flex items-center gap-3 text-[15px] text-ink-2">
          <Icon name="bed" size={20} />
          {day.removed_offer ? (
            <span>
              <span className="font-medium text-terracotta-strong">The offer you chose was removed by the company</span>
              <span className="block text-sm">{day.removed_offer}. Pick another hotel for this night.</span>
            </span>
          ) : (
            'No hotel picked for this night yet.'
          )}
        </p>
        {action}
      </div>
    )
  return (
    <div className="mt-5 flex flex-wrap items-center gap-5 rounded-[20px] bg-muted p-2.5 pr-5 sm:flex-nowrap">
      <img src={hotelPhoto(hotel.hotel_id)} alt="" className="h-[90px] w-[120px] shrink-0 rounded-xl object-cover" />
      <div className="min-w-0 flex-1">
        <p className="eyebrow text-ink-3">Tonight</p>
        <p className="mt-1.5 text-lg font-medium">
          {hotel.hotel_name}
          {hotel.stars ? <span className="ml-2 text-base tracking-wider text-ink">{'★'.repeat(hotel.stars)}</span> : null}
        </p>
        <p className="mt-1 text-sm text-ink-2">
          {[...hotelIncludes(hotel), `by ${hotel.company_name}`].join(' · ')}
        </p>
        {!hotel.available ? (
          <p className="mt-1.5 text-sm font-medium text-terracotta-strong">No longer offered — pick another hotel for this night.</p>
        ) : hotel.price_changed ? (
          <p className="mt-1.5 text-sm text-terracotta-strong">
            The company changed the price to {formatEgp(hotel.current_price_per_night)} a night. Your trip still counts the price you chose; choose it
            again to update.
          </p>
        ) : null}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2">
        <p className="text-lg font-medium">
          {formatEgp(hotel.price_per_night)} <span className="text-xs font-normal text-ink-3">/ night</span>
        </p>
        {action}
      </div>
    </div>
  )
}

function CostCard({ trip }: { trip: TripViewData }) {
  const travelers = trip.travelers ?? 1
  const rooms = trip.rooms ?? 1
  const cost = costBreakdown(trip.itinerary, trip.total_cost, travelers, rooms)
  const rows = [
    { label: `Hotels · ${plural(cost.nights, 'night')}${travelers > 1 ? ' · your share' : ''}`, value: cost.hotels },
    { label: 'Tickets', value: cost.tickets },
    { label: 'Food, transport & extras', value: cost.other },
  ].filter((r) => r.value > 0)
  const budget = trip.budget_total ?? null
  const used = budget ? Math.min(1, trip.total_cost / budget) : null

  return (
    <section className="rounded-[20px] border border-line bg-card p-6">
      <p className="text-sm text-ink-2">Estimated cost per person</p>
      <p className="mt-4 flex flex-wrap items-baseline gap-2">
        <span className="font-display text-[40px] leading-none">{formatEgp(trip.total_cost)}</span>
        {budget && <span className="text-sm text-ink-3">of {formatNumber(budget)}</span>}
      </p>
      {travelers > 1 && trip.group_cost !== undefined && (
        <p className="mt-2 text-sm text-ink-2">
          {formatEgp(trip.group_cost)} for {plural(travelers, 'traveler')} · {plural(rooms, 'room')} of two
        </p>
      )}
      {used !== null && (
        <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-track">
          <span className={`block h-full rounded-full ${trip.over_budget ? 'bg-terracotta' : 'bg-nile'}`} style={{ width: `${used * 100}%` }} />
        </div>
      )}
      <dl className="mt-4 divide-y divide-line text-sm">
        {rows.map((r) => (
          <div key={r.label} className="flex items-center justify-between py-2.5">
            <dt className="text-ink-2">{r.label}</dt>
            <dd className="font-medium tabular-nums">{formatEgp(r.value)}</dd>
          </div>
        ))}
      </dl>
      {trip.over_budget && budget && (
        <p className="mt-3 flex gap-2 rounded-xl bg-terracotta-soft px-3.5 py-3 text-sm text-terracotta-strong">
          <Icon name="alert" size={16} className="mt-0.5 shrink-0" />
          {formatEgp(trip.total_cost - budget)} over your budget.
        </p>
      )}
      <p className="mt-3 text-xs text-ink-4">{hasUnpriced(trip.itinerary) && `${UNPRICED_NOTE} `}Estimates. Final prices are confirmed when you book.</p>
    </section>
  )
}

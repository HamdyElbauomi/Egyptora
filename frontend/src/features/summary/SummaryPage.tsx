import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useSaveTrip, useShareTrip, useSummary, type Summary, type Trip } from '@/api/queries'
import { useMyBookings } from '@/api/bookings'
import { Button, ButtonLink } from '@/components/ui/Button'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { formatDate, formatDateRange, formatEgp, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { buildIcs, downloadFile } from '@/lib/ics'
import { TripDetailsDialog } from '../trips/edit/TripDetailsDialog'
import { useCurrentTrip } from '../trips/TripLayout'
import { itemTitle } from '../trips/tripMath'

/** Where the money goes, the hotels to book, and Save / Share. */
export function SummaryPage() {
  const trip = useCurrentTrip()
  const summary = useSummary(trip.id)
  const save = useSaveTrip(trip.id)
  const toast = useToast()
  const [details, setDetails] = useState(false)

  if (summary.isPending) return <PageLoader label="Adding it all up…" />
  if (summary.isError) return <ErrorState title="We couldn’t load the summary" action={<Button onClick={() => summary.refetch()}>Try again</Button>} />

  const s = summary.data
  const saved = trip.status === 'saved'
  const dates = formatDateRange(s.start_date, s.end_date)

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-12 lg:px-16 lg:py-10">
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div className="min-w-0">
          <Eyebrow>Trip summary</Eyebrow>
          <h1 className="mt-4 font-display text-[40px] leading-[1.1] sm:text-[56px]">
            {s.title}, <em>at a glance.</em>
          </h1>
          <p className="mt-3 text-[17px] text-ink-2">
            {[dates || 'No start date yet', plural(s.days, 'day'), plural(trip.travelers, 'traveler'), plural(s.places_count, 'place')].join(' · ')}
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5 print:hidden">
          <Button
            variant="outline"
            icon="cal"
            onClick={() => addToCalendar(trip)}
            disabled={!trip.start_date}
            title={trip.start_date ? undefined : 'Set a start date first'}
          >
            Add to calendar
          </Button>
          <Button variant="outline" icon="download" onClick={() => window.print()}>
            Download PDF
          </Button>
          <Button variant="outline" icon="edit" onClick={() => setDetails(true)}>
            Edit
          </Button>
          <Button
            icon={saved ? 'check' : 'bookmark'}
            loading={save.isPending}
            disabled={saved}
            onClick={() => save.mutate(undefined, { onSuccess: () => toast('Trip saved'), onError: (err) => toast(err.message, 'error') })}
          >
            {saved ? 'Saved' : 'Save trip'}
          </Button>
        </div>
      </div>

      <div className="mt-10 grid gap-8 lg:grid-cols-[minmax(0,1fr)_420px]">
        <DayList trip={trip} summary={s} />
        <div className="flex flex-col gap-5">
          <CostCard summary={s} />
          <HotelsToBook trip={trip} summary={s} />
          <ShareCard trip={trip} summary={s} />
        </div>
      </div>
      <TripDetailsDialog trip={trip} open={details} onClose={() => setDetails(false)} />
    </div>
  )
}

function addToCalendar(trip: Trip) {
  const days = trip.itinerary
    .filter((d) => d.date)
    .map((d) => ({
      date: d.date!,
      title: `Egyptora · Day ${d.day_number} · ${d.city_name}`,
      details: [d.items.map(itemTitle).join(', '), d.hotel ? `Hotel: ${d.hotel.hotel_name}` : null].filter(Boolean).join('\n'),
    }))
  downloadFile(`egyptora-trip-${trip.id}.ics`, buildIcs(trip.id, days), 'text/calendar')
}

function DayList({ trip, summary }: { trip: Trip; summary: Summary }) {
  return (
    <ol className="self-start">
      {summary.per_day.map((d, i) => {
        const day = trip.itinerary.find((x) => x.day_number === d.day_number)
        const stops = day?.items.map(itemTitle).join(' · ')
        const prev = summary.per_day[i - 1]?.city_name
        const city = prev && prev !== d.city_name ? `${prev} → ${d.city_name}` : d.city_name
        return (
          <li key={d.day_number} className="border-b border-line-divider">
            <Link
              to={`/trips/${trip.id}?day=${d.day_number}`}
              className="group grid grid-cols-[64px_1fr] items-center gap-x-6 gap-y-1 py-5 sm:grid-cols-[72px_180px_1fr]"
            >
              <span className="row-span-2 font-display text-[44px] leading-none text-terracotta sm:row-span-1">{String(d.day_number).padStart(2, '0')}</span>
              <span>
                <span className="block font-medium group-hover:text-terracotta">{city}</span>
                {d.date && <span className="block text-xs text-ink-3">{formatDate(d.date)}</span>}
              </span>
              <span className="text-sm text-ink-2">
                {stops || 'A free day'}
                {d.hotel_name && <span className="mt-1 block text-xs text-ink-3">Night at {d.hotel_name}</span>}
              </span>
            </Link>
          </li>
        )
      })}
    </ol>
  )
}

function CostCard({ summary }: { summary: Summary }) {
  const c = summary.costs
  const rows = [
    { label: `Hotels · ${plural(summary.nights_with_hotel, 'night')}${summary.travelers > 1 ? ' · your share' : ''}`, value: c.hotels },
    { label: 'Tickets', value: c.tickets },
    { label: 'Food, transport & extras', value: c.other },
  ]
  return (
    <section className="rounded-[20px] bg-inverse p-6 text-on-dark">
      <p className="text-sm text-on-dark-muted">Estimated total per person</p>
      <p className="mt-4 font-display text-[56px] leading-none">{formatEgp(c.total)}</p>
      {summary.travelers > 1 && (
        <p className="mt-2 text-sm text-on-dark-muted">
          {formatEgp(summary.group_cost)} for {plural(summary.travelers, 'traveler')} · {plural(summary.rooms, 'room')} of two
        </p>
      )}
      <dl className="mt-5 text-sm">
        {rows.map((r) => (
          <div key={r.label} className="flex justify-between py-2">
            <dt className="text-on-dark-muted">{r.label}</dt>
            <dd className={r.value ? 'font-medium tabular-nums' : 'text-on-dark-muted'}>{r.value ? formatEgp(r.value) : 'Not included'}</dd>
          </div>
        ))}
      </dl>
      {summary.remaining !== null && summary.remaining !== undefined && (
        <p className={`mt-3 rounded-xl px-3.5 py-2.5 text-sm ${summary.over_budget ? 'bg-terracotta' : 'bg-nile'}`}>
          {summary.over_budget
            ? `${formatEgp(-summary.remaining)} over your ${formatEgp(summary.budget_total ?? 0)} budget`
            : `${formatEgp(summary.remaining)} left of your ${formatEgp(summary.budget_total ?? 0)} budget`}
        </p>
      )}
      <p className="mt-3 text-xs text-on-dark-muted">Estimates. Final prices are confirmed when you book.</p>
    </section>
  )
}

function HotelsToBook({ trip, summary }: { trip: Trip; summary: Summary }) {
  const bookings = useMyBookings(trip.id).data ?? []
  if (summary.hotels.length === 0) return null
  return (
    <section className="rounded-[20px] border border-line bg-card p-6">
      <h2 className="text-lg font-medium">Hotels to book</h2>
      <ul className="mt-4 space-y-3.5">
        {summary.hotels.map((h) => {
          const hotelId = trip.itinerary.find((d) => d.hotel?.offer_id === h.offer_id)?.hotel?.hotel_id
          const booked = bookings.find((b) => b.offer_id === h.offer_id && !['cancelled', 'rejected', 'expired'].includes(b.status))
          return (
            <li key={`${h.offer_id}-${h.first_night}`} className="flex items-center gap-3.5">
              <img src={hotelPhoto(hotelId ?? h.offer_id)} alt="" className="size-12 shrink-0 rounded-lg object-cover" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{h.hotel_name}</p>
                <p className="truncate text-xs text-ink-3">
                  {[h.first_night && formatDate(h.first_night), plural(h.nights, 'night'), h.rooms > 1 && plural(h.rooms, 'room'), h.company_name]
                    .filter(Boolean)
                    .join(' · ')}
                </p>
              </div>
              {booked ? (
                <Link to={`/bookings/${booked.id}`} className="shrink-0 rounded-full bg-nile-soft px-3 py-1.5 text-xs font-medium text-nile-strong">
                  {booked.status === 'paid' ? 'Booked' : 'Requested'}
                </Link>
              ) : hotelId ? (
                <ButtonLink to={`/trips/${trip.id}/hotels/${hotelId}`} variant="outline" size="sm">
                  Book
                </ButtonLink>
              ) : null}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

function ShareCard({ trip, summary }: { trip: Trip; summary: Summary }) {
  const share = useShareTrip(trip.id)
  const toast = useToast()
  const link = summary.share_token ? `${window.location.origin}/shared/${summary.share_token}` : null
  const [includeNotes, setIncludeNotes] = useState(false) // SEC-016: the stops' notes stay private by default
  const [days, setDays] = useState('')

  const copy = async () => {
    if (!link) return
    try {
      await navigator.clipboard.writeText(link)
      toast('Link copied')
    } catch {
      toast('Couldn’t copy — select the link and copy it', 'error')
    }
  }

  return (
    <section id="share" className="scroll-mt-24 rounded-[20px] bg-nile-soft p-6 print:hidden">
      <h2 className="flex items-center gap-2.5 font-medium">
        <Icon name="share" size={18} /> Share with your travel group
      </h2>
      {link ? (
        <>
          <div className="mt-4 flex items-center gap-2 rounded-full bg-card p-1.5 pl-4">
            <input
              readOnly
              value={link}
              aria-label="Share link"
              onFocus={(e) => e.target.select()}
              className="min-w-0 flex-1 bg-transparent text-sm text-ink-2 outline-none"
            />
            <Button size="sm" variant="dark" icon="link" onClick={copy}>
              Copy link
            </Button>
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-ink-2">
            <span>
              Anyone with the link sees the latest plan. They can’t change it.{' '}
              {summary.share_include_notes ? 'Your notes on stops are included.' : 'Your notes on stops are not included.'}{' '}
              {summary.share_expires_at
                ? `The link works until ${formatDate(summary.share_expires_at.slice(0, 10), true)}.`
                : 'The link works until you stop sharing.'}
            </span>
            <button
              type="button"
              onClick={() => share.mutate(false, { onSuccess: () => toast('The link no longer works') })}
              disabled={share.isPending}
              className="shrink-0 font-medium hover:text-terracotta"
            >
              Stop sharing
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="mt-2 text-sm text-ink-2">Make a view-only link. Friends can copy the trip to their own account.</p>
          <label className="mt-4 flex items-center gap-2.5 text-sm text-ink-2">
            <input type="checkbox" className="size-4 accent-[#2e6a58]" checked={includeNotes} onChange={(e) => setIncludeNotes(e.target.checked)} />
            Include my notes on stops
          </label>
          <label className="mt-2.5 flex items-center gap-2.5 text-sm text-ink-2">
            Link works
            <select value={days} onChange={(e) => setDays(e.target.value)} className="h-9 rounded-lg border border-line-strong bg-card px-2 text-sm text-ink">
              <option value="">until I stop sharing</option>
              <option value="7">for 7 days</option>
              <option value="30">for 30 days</option>
              <option value="90">for 90 days</option>
            </select>
          </label>
          <Button
            className="mt-4 w-full"
            icon="share"
            loading={share.isPending}
            onClick={() =>
              share.mutate({ include_notes: includeNotes, expires_in_days: days ? Number(days) : null }, { onError: (err) => toast(err.message, 'error') })
            }
          >
            Create a share link
          </Button>
        </>
      )}
    </section>
  )
}

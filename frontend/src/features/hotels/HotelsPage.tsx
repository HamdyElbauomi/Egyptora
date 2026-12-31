import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useFilteredHotels, useHotelSearch, type HotelFilters } from '@/api/hotels'
import { useChooseOffer, useHotelOffers, type HotelCard, type HotelOffer, type Trip, type TripDay } from '@/api/queries'
import { Button } from '@/components/ui/Button'
import { Dialog } from '@/components/ui/Dialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon, type IconName } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { formatEgp, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { useOptionalTrip } from '../trips/TripLayout'
import { AiNote } from '@/components/ui/AiNote'
import { TripNights } from './TripNights'

const EXAMPLES = ['4-star hotel in Luxor under 2,000 with breakfast', 'Hotels in Aswan with free cancellation', 'فندق رخيص في القاهرة']

const SORTS: { key: HotelFilters['sort']; label: string }[] = [
  { key: 'price', label: 'Lowest price' },
  { key: 'stars', label: 'Most stars' },
  { key: 'name', label: 'Name' },
]

const PAGE = 10

/** T9 · Search hotels in plain words (or browse a city), see the two best offers per hotel, open one to compare. */
export function HotelsPage() {
  const trip = useOptionalTrip()
  const search = useHotelSearch()
  const [question, setQuestion] = useState('')
  const [mode, setMode] = useState<'search' | 'browse'>('browse')
  const [params, setParams] = useSearchParams()
  const night = trip?.itinerary.find((d) => d.day_number === Number(params.get('day'))) ?? trip?.itinerary[0]
  const [filters, setFilters] = useState<HotelFilters>({ city_id: night?.city_id, sort: 'price' })
  const browse = useFilteredHotels(filters, mode === 'browse')
  const [shown, setShown] = useState(PAGE)

  const ask = (q: string) => {
    const text = q.trim()
    if (!text) return
    setQuestion(text)
    setMode('search')
    setShown(PAGE)
    search.mutate({ question: text, trip_id: trip?.id ?? null }, { onSuccess: (r) => r.fallback && setMode('browse') })
  }

  /** Picking a night also lists the hotels of that night's city below. */
  const pickNight = (day: TripDay) => {
    setParams({ day: String(day.day_number) }, { replace: true })
    if (day.city_id !== filters.city_id) {
      setFilters({ ...filters, city_id: day.city_id })
      setMode('browse')
      setShown(PAGE)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    ask(question)
  }

  const result = mode === 'search' ? search.data : undefined
  const all = mode === 'search' ? (result?.results ?? []) : (browse.data?.data ?? [])
  const hotels = sortHotels(all, filters.sort)
  const loading = mode === 'search' ? search.isPending : browse.isPending
  const understood = result?.understood ? result.understood.split(/\s*·\s*|,\s*/).filter(Boolean) : []
  const cityName = hotels[0] && hotels.every((h) => h.city_id === hotels[0].city_id) ? hotels[0].city_name : null
  const base = trip ? `/trips/${trip.id}/hotels` : '/hotels'

  return (
    <>
      {trip && night && <TripNights trip={trip} day={night} onSelect={pickNight} />}
      <section id="search" className="scroll-mt-4 bg-muted">
        <div className="mx-auto max-w-[1440px] px-4 pt-10 pb-8 sm:px-12 lg:px-24 lg:pt-14">
          <div className="flex flex-wrap items-end justify-between gap-6">
            <div>
              <Eyebrow>{trip ? 'Want a different hotel?' : 'Hotels'}</Eyebrow>
              {trip ? (
                <h2 className="mt-3 font-display text-[32px] leading-tight sm:text-[40px]">
                  Search like you’d <em>ask a friend.</em>
                </h2>
              ) : (
                <h1 className="mt-4 font-display text-[44px] leading-[1.08] sm:text-[56px]">
                  Search like you’d
                  <br />
                  <em>ask a friend.</em>
                </h1>
              )}
            </div>
            <ul className="hidden text-right text-sm text-ink-2 md:block">
              <li>Name a city: “in Aswan”</li>
              <li>Add a price: “under 2,000”</li>
              <li>Stars or style: “4-star”, “luxury”</li>
              <li>Arabic works too: “فندق 4 نجوم في الأقصر”</li>
            </ul>
          </div>
          <form onSubmit={submit} className="mt-6 flex items-center gap-3 rounded-full bg-card p-2 pl-6 shadow-float">
            <Icon name="search" size={22} className="shrink-0 text-terracotta" />
            <label htmlFor="hotel-q" className="sr-only">
              Describe the hotel you want
            </label>
            <input
              id="hotel-q"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={300}
              placeholder="4-star hotel in Luxor under 2,000 a night with breakfast"
              className="min-w-0 flex-1 bg-transparent py-3 text-lg outline-none placeholder:text-ink-4"
            />
            <Button type="submit" size="lg" loading={search.isPending} disabled={!question.trim()}>
              Search
            </Button>
          </form>
          <AiNote what="Your search" className="mt-2 pl-6" />
          <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
            {mode === 'search' && understood.length > 0 ? (
              <>
                <span className="text-ink-2">Understood as</span>
                {understood.map((u) => (
                  <span key={u} className="flex items-center gap-1.5 rounded-full bg-inverse px-3.5 py-1.5 text-on-dark">
                    <Icon name={chipIcon(u)} size={14} />
                    {u}
                  </span>
                ))}
                <button type="button" onClick={() => setMode('browse')} className="ml-2 text-terracotta hover:text-terracotta-strong">
                  Clear
                </button>
              </>
            ) : (
              <>
                <span className="text-ink-2">Try</span>
                {EXAMPLES.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => ask(ex)}
                    className="rounded-full border border-line-strong bg-card px-3.5 py-1.5 hover:border-line-muted"
                  >
                    {ex}
                  </button>
                ))}
              </>
            )}
          </div>
          {search.data?.fallback && mode === 'browse' && <p className="mt-4 rounded-2xl bg-gold-soft px-4 py-3 text-sm text-ink">{search.data.message}</p>}
        </div>
      </section>

      <div className="mx-auto grid max-w-[1440px] gap-8 px-4 py-10 sm:px-12 lg:grid-cols-[230px_minmax(0,1fr)] lg:px-24">
        <aside className="space-y-8">
          <RadioGroup
            title="Sort by"
            options={SORTS.map((s) => ({ key: s.key, label: s.label }))}
            value={filters.sort}
            onChange={(sort) => setFilters({ ...filters, sort: sort as HotelFilters['sort'] })}
          />
          {mode === 'browse' && (
            <RadioGroup
              title="Stars"
              options={[{ key: '', label: 'Any' }, ...[5, 4, 3].map((n) => ({ key: String(n), label: `${n} stars` }))]}
              value={filters.stars ? String(filters.stars) : ''}
              onChange={(v) => setFilters({ ...filters, stars: v ? Number(v) : undefined })}
            />
          )}
          <p className="rounded-2xl bg-nile-soft p-5 text-sm text-ink-2">
            <Icon name="shield" size={20} className="mb-2 text-ink" />
            Every company here is verified by Egyptora. Prices are per room, per night.
          </p>
        </aside>

        <section className="min-w-0">
          {loading ? (
            <PageLoader label="Finding hotels…" />
          ) : mode === 'browse' && browse.isError ? (
            <ErrorState title="We couldn’t load hotels" action={<Button onClick={() => browse.refetch()}>Try again</Button>} />
          ) : (
            <>
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <h2 className="font-display text-[28px]">
                  {plural(hotels.length, 'hotel')}
                  {cityName ? ` in ${cityName}` : ''}
                </h2>
                <p className="text-sm text-ink-3">
                  {mode === 'search' && result?.message ? result.message : `Showing ${Math.min(shown, hotels.length)} of ${hotels.length}`}
                </p>
              </div>
              {hotels.length === 0 ? (
                <p className="mt-6 rounded-[20px] border border-dashed border-line-strong p-10 text-center text-ink-2">
                  No hotels match. Try another city or a higher price.
                </p>
              ) : (
                <ul className="mt-5 space-y-4">
                  {hotels.slice(0, shown).map((hotel) => (
                    <li key={hotel.id}>
                      <HotelResult hotel={hotel} to={`${base}/${hotel.id}`} inTrip={trip?.itinerary.some((d) => d.hotel?.hotel_id === hotel.id)} />
                    </li>
                  ))}
                </ul>
              )}
              {shown < hotels.length && (
                <div className="mt-6 text-center">
                  <Button variant="outline" onClick={() => setShown((n) => n + PAGE)}>
                    Show more hotels
                  </Button>
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </>
  )
}

function sortHotels(list: HotelCard[], sort: HotelFilters['sort']): HotelCard[] {
  const copy = [...list]
  if (sort === 'price') copy.sort((a, b) => (a.min_price ?? Infinity) - (b.min_price ?? Infinity))
  if (sort === 'stars') copy.sort((a, b) => (b.stars ?? 0) - (a.stars ?? 0))
  if (sort === 'name') copy.sort((a, b) => a.name.localeCompare(b.name))
  return copy
}

function chipIcon(text: string): IconName {
  if (/★|star/i.test(text)) return 'star'
  if (/egp|under|max|price|cheap/i.test(text)) return 'sliders'
  if (/breakfast|board/i.test(text)) return 'food'
  if (/cancel/i.test(text)) return 'check'
  return 'pin'
}

function RadioGroup({
  title,
  options,
  value,
  onChange,
}: {
  title: string
  options: { key: string; label: string }[]
  value: string
  onChange: (v: string) => void
}) {
  return (
    <fieldset>
      <legend className="eyebrow text-ink-3">{title}</legend>
      <div className="mt-3 space-y-1">
        {options.map((o) => (
          <button
            key={o.key}
            type="button"
            role="radio"
            aria-checked={value === o.key}
            onClick={() => onChange(o.key)}
            className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-left text-sm ${value === o.key ? 'bg-card font-medium' : 'text-ink-2 hover:bg-card/60'}`}
          >
            <span className={`grid size-4 place-items-center rounded-full ${value === o.key ? '' : 'border border-line-strong'}`}>
              {value === o.key && <span className="size-2 rounded-full bg-terracotta" />}
            </span>
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  )
}

const AMENITY: Record<string, string> = { wifi: 'Wi-Fi' }

/** A hotel with its two best offers (lowest and best value) and a link to compare all of them. */
function HotelResult({ hotel, to, inTrip }: { hotel: HotelCard; to: string; inTrip?: boolean }) {
  const offers = useHotelOffers(hotel.offers_count ? hotel.id : undefined, 'lowest').data?.offers ?? []
  const top = [offers.find((o) => o.is_lowest), offers.find((o) => o.is_best_value && !o.is_lowest)].filter((o): o is HotelOffer => Boolean(o))
  const amenities = hotel.amenities.slice(0, 3).map((a) => AMENITY[a] ?? a.charAt(0).toUpperCase() + a.slice(1))
  return (
    <article
      className={`grid overflow-hidden rounded-[20px] border bg-card md:grid-cols-[240px_minmax(0,1fr)_300px] ${inTrip ? 'border-nile' : 'border-line'}`}
    >
      <img src={hotelPhoto(hotel.id, hotel.image_url)} alt="" className="h-48 w-full object-cover md:h-full md:min-h-[200px]" />
      <div className="p-6">
        {hotel.stars ? <p className="text-sm tracking-wider text-gold">{'★'.repeat(hotel.stars)}</p> : null}
        <h3 className="mt-2 font-display text-[26px] leading-tight">
          <Link to={to} className="hover:text-terracotta">
            {hotel.name}
          </Link>
        </h3>
        <p className="mt-2 flex items-center gap-1.5 text-sm text-ink-2">
          <Icon name="pin" size={15} />
          {[hotel.city_name, hotel.address].filter(Boolean).join(' · ')}
        </p>
        {amenities.length > 0 && <p className="mt-2 text-sm text-ink-3">{amenities.join(' · ')}</p>}
        {inTrip && (
          <p className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-nile-soft px-2.5 py-1 text-xs font-medium text-nile-strong">
            <Icon name="check" size={13} /> In your trip
          </p>
        )}
      </div>
      <div className="flex flex-col justify-center gap-3 border-t border-line p-5 md:border-t-0 md:border-l">
        {top.length > 0 ? (
          top.map((o) => (
            <div key={o.offer_id} className="flex items-end justify-between gap-3">
              <div className="min-w-0">
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
                  {[o.is_lowest && 'Lowest', o.is_best_value && 'Best value'].filter(Boolean).join(' & ').replace('Lowest & Best value', 'Lowest & best value')}
                </span>
                <p className="mt-1 truncate text-xs text-ink-2">
                  {o.company.name}
                  {o.company.trust_score ? ` · ★ ${o.company.trust_score.toFixed(1)}` : ''}
                </p>
              </div>
              <p className="shrink-0 text-lg font-medium">
                {formatEgp(o.price_per_night)} <span className="text-xs font-normal text-ink-3">/ night</span>
              </p>
            </div>
          ))
        ) : hotel.min_price ? (
          <p className="text-lg font-medium">from {formatEgp(hotel.min_price)}</p>
        ) : (
          <p className="text-sm text-ink-3">No offers right now</p>
        )}
        {hotel.offers_count > 0 && (
          <Link
            to={to}
            className="mt-1 flex items-center justify-center gap-2 rounded-full border border-line-strong py-2.5 text-sm font-medium hover:border-line-muted"
          >
            Compare {plural(hotel.offers_count, 'offer')} <Icon name="arrowR" size={16} />
          </Link>
        )}
      </div>
    </article>
  )
}

export function ChooseNights({ trip, choice, onClose }: { trip: Trip; choice: { hotel: HotelCard; offer: HotelOffer } | null; onClose: () => void }) {
  return (
    <Dialog
      open={choice !== null}
      onClose={onClose}
      title={choice ? `${choice.hotel.name}` : ''}
      description={choice ? `via ${choice.offer.company.name} · ${formatEgp(choice.offer.price_per_night)} / night` : undefined}
    >
      {choice && <NightsForm key={choice.offer.offer_id} trip={trip} choice={choice} onDone={onClose} />}
    </Dialog>
  )
}

function NightsForm({ trip, choice, onDone }: { trip: Trip; choice: { hotel: HotelCard; offer: HotelOffer }; onDone: () => void }) {
  const choose = useChooseOffer(trip.id)
  const toast = useToast()
  const nights = trip.itinerary.filter((d) => d.city_id === choice.hotel.city_id)
  const [picked, setPicked] = useState<number[]>(nights.map((d) => d.id))
  const [busy, setBusy] = useState(false)

  const apply = async () => {
    setBusy(true)
    try {
      for (const id of picked) await choose.mutateAsync({ dayId: id, offerId: choice.offer.offer_id })
      toast(`${choice.hotel.name} set for ${plural(picked.length, 'night')}`)
      onDone()
    } catch (err) {
      toast(err instanceof Error ? err.message : 'Couldn’t set the hotel', 'error')
      setBusy(false)
    }
  }

  return (
    <div>
      <p className="text-[15px] font-semibold text-ink-2">Which nights?</p>
      <ul className="mt-3 flex flex-col gap-2">
        {nights.map((d) => (
          <li key={d.id}>
            <label className="flex cursor-pointer items-center gap-3 rounded-2xl border border-line bg-raised px-4 py-3">
              <input
                type="checkbox"
                className="size-4 accent-[#a64b28]"
                checked={picked.includes(d.id)}
                onChange={() => setPicked((p) => (p.includes(d.id) ? p.filter((x) => x !== d.id) : [...p, d.id]))}
              />
              <span className="flex-1">
                <span className="font-semibold">Day {d.day_number}</span>
                <span className="block text-sm text-ink-3">Now: {d.hotel ? `${d.hotel.hotel_name} · ${formatEgp(d.hotel.price_per_night)}` : 'no hotel'}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <div className="mt-5 flex justify-end gap-3">
        <Button variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button onClick={apply} loading={busy} disabled={picked.length === 0}>
          Use for {plural(picked.length, 'night')}
        </Button>
      </div>
    </div>
  )
}

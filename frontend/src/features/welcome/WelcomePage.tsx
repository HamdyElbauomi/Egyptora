import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useLanding, type FeaturedOffer, type ReadyTrip } from '@/api/landing'
import { useCities } from '@/api/queries'
import { PublicFooter, PublicNav } from '@/components/layout/PublicNav'
import { ButtonLink, Button } from '@/components/ui/Button'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon, type IconName } from '@/components/ui/Icon'
import { BUDGETS, loadDraft, saveDraft, type BudgetLevel } from '@/features/plan/draft'
import { formatEgp, formatNumber } from '@/lib/format'
import { HERO, NILE_PHOTO, PHOTOS, SCAN_PHOTO, cityPhoto, hotelPhoto } from '@/lib/photos'

const FEATURES: { icon: IconName; title: string; text: string }[] = [
  {
    icon: 'spark',
    title: 'A full plan in seconds',
    text: 'Built from what you love',
  },
  {
    icon: 'shield',
    title: 'Verified local companies',
    text: 'Every partner checked by our team',
  },
  {
    icon: 'chart',
    title: 'Prices that compete',
    text: 'Several offers, one best price',
  },
  { icon: 'chat', title: 'Edit it by chatting', text: 'In Arabic or English' },
]

const STEPS = [
  ['01', 'Tell us what you love', 'History, beaches, food, adventure — pick your interests, budget and how many days you have.'],
  ['02', 'Get a day-by-day plan', 'Places in a smart order, travel times, and the best hotel offer for each night.'],
  ['03', 'Shape it by chatting', '“Swap the museum for a felucca ride” — every change shows its cost before you keep it.'],
]

const COLUMNS = [
  {
    letter: 'E',
    city: 'Cairo',
    match: 'Cairo',
    note: 'Islamic Cairo · museums',
    photo: PHOTOS.cairo,
  },
  {
    letter: 'G',
    city: 'Giza',
    match: 'Cairo',
    note: 'Pyramids · the Sphinx',
    photo: PHOTOS.giza,
  },
  {
    letter: 'Y',
    city: 'Luxor',
    match: 'Luxor',
    note: 'Karnak · Valley of the Kings',
    photo: PHOTOS.luxor,
  },
  {
    letter: 'P',
    city: 'Aswan',
    match: 'Aswan',
    note: 'Philae · the Nile',
    photo: PHOTOS.aswan,
  },
  {
    letter: 'T',
    city: 'Hurghada',
    match: 'Hurghada',
    note: 'Red Sea · reefs',
    photo: PHOTOS.hurghada,
  },
]

const DAY_OPTIONS = [3, 5, 7, 9, 12, 14]

export function WelcomePage() {
  return (
    <div className="min-h-dvh bg-canvas">
      <Hero />
      <Trust />
      <HowItWorks />
      <Destinations />
      <ReadyTrips />
      <OfferBanner />
      <ScanSection />
      <Partners />
      <PublicFooter />
    </div>
  )
}

/** Saves a starting point for the planner, then opens it on the interests step. */
function useStartPlan() {
  const navigate = useNavigate()
  const cities = useCities()
  return (choice: { cityNames?: string[]; cityIds?: number[]; interestIds?: number[]; days?: number; budget?: BudgetLevel | null }) => {
    const draft = loadDraft()
    const ids =
      choice.cityIds ??
      (choice.cityNames ?? [])
        .map((n) => cities.data?.find((c) => c.name.toLowerCase().includes(n.toLowerCase()))?.id)
        .filter((id): id is number => id !== undefined)
    saveDraft({
      ...draft,
      ...(choice.days ? { days: choice.days } : {}),
      ...(choice.budget ? { budgetLevel: choice.budget } : {}),
      ...(choice.interestIds?.length ? { interestIds: choice.interestIds } : {}),
      ...(choice.cityNames || choice.cityIds ? { cityIds: ids, suggest: ids.length === 0 } : {}),
    })
    navigate('/plan/interests')
  }
}

function Hero() {
  return (
    <section className="relative pb-24 lg:pb-14">
      <div
        className="relative flex min-h-[640px] flex-col bg-cover bg-center lg:min-h-[820px]"
        style={{
          backgroundImage: `linear-gradient(90deg, rgba(23,18,13,.8) 0%, rgba(23,18,13,.3) 55%, rgba(23,18,13,0) 100%), url("${HERO}")`,
        }}
      >
        <PublicNav onImage />
        <div className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col justify-center px-4 pb-28 sm:px-12 lg:px-16">
          <Eyebrow tone="light">AI trip planner for Egypt</Eyebrow>
          <h1 className="mt-6 max-w-[760px] font-display text-[52px] leading-[1.05] text-on-dark sm:text-[72px] lg:text-[88px] lg:leading-[96px]">
            Egypt, planned
            <br />
            <em className="text-sand">around you.</em>
          </h1>
          <p className="mt-6 max-w-[560px] text-[17px] leading-relaxed text-on-dark-muted sm:text-lg">
            Tell us what you love. Egyptora builds a day-by-day trip — places, timing and the best hotel offer for every night — and you shape it just by
            chatting.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <ButtonLink to="/plan" variant="accent" size="lg" icon="arrowR">
              Plan my trip
            </ButtonLink>
            <ButtonLink to="/scan" variant="light" size="lg" icon="camera">
              Scan a monument
            </ButtonLink>
          </div>
        </div>
        <div aria-hidden className="absolute right-16 bottom-36 hidden flex-col items-end gap-2 text-on-dark xl:flex">
          <span className="font-display text-2xl">01</span>
          <span className="h-px w-[120px] bg-on-dark/60" />
          <span className="eyebrow">Giza</span>
          <span className="eyebrow">Egypt</span>
          <span className="eyebrow">c. 2600 BCE</span>
        </div>
      </div>
      <PlanBar />
    </section>
  )
}

function PlanBar() {
  const cities = useCities()
  const start = useStartPlan()
  const [city, setCity] = useState('')
  const [days, setDays] = useState(7)
  const [budget, setBudget] = useState<BudgetLevel>('mid')
  const field = 'w-full appearance-none bg-transparent text-[15px] font-semibold text-ink outline-none'
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        start({ cityNames: city ? [city] : [], days, budget })
      }}
      className="absolute inset-x-4 bottom-0 z-10 mx-auto flex max-w-[1312px] flex-col gap-4 rounded-[28px] border border-line bg-card p-5 shadow-float sm:inset-x-12 lg:inset-x-16 lg:flex-row lg:items-center lg:gap-6 lg:rounded-full lg:py-3 lg:pr-3 lg:pl-10"
    >
      <BarField icon="pin" label="Where to">
        <select aria-label="Where to" value={city} onChange={(e) => setCity(e.target.value)} className={field}>
          <option value="">Suggest for me</option>
          {cities.data?.map((c) => (
            <option key={c.id} value={c.name}>
              {c.name}
            </option>
          ))}
        </select>
      </BarField>
      <BarField icon="cal" label="How long">
        <select aria-label="How long" value={days} onChange={(e) => setDays(Number(e.target.value))} className={field}>
          {DAY_OPTIONS.map((d) => (
            <option key={d} value={d}>
              {d} days
            </option>
          ))}
        </select>
      </BarField>
      <BarField icon="sliders" label="Budget">
        <select aria-label="Budget" value={budget} onChange={(e) => setBudget(e.target.value as BudgetLevel)} className={field}>
          {BUDGETS.map((b) => (
            <option key={b.level} value={b.level}>
              {b.tier}
            </option>
          ))}
        </select>
      </BarField>
      <Button type="submit" size="lg" icon="spark" className="shrink-0">
        Plan my trip
      </Button>
    </form>
  )
}

function BarField({ icon, label, children }: { icon: IconName; label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-1 items-center gap-3 border-line lg:border-l lg:pl-6 lg:first:border-l-0 lg:first:pl-0">
      <Icon name={icon} size={22} className="text-terracotta" />
      <div className="min-w-0 flex-1">
        <p className="text-xs text-ink-4">{label}</p>
        {children}
      </div>
    </div>
  )
}

function Trust() {
  return (
    <section className="mx-auto grid max-w-[1440px] gap-6 px-4 pt-10 pb-16 sm:grid-cols-2 sm:px-12 lg:grid-cols-4 lg:px-16 lg:pb-20">
      {FEATURES.map((f) => (
        <div key={f.title} className="flex items-center gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-full bg-terracotta-soft text-terracotta-strong">
            <Icon name={f.icon} size={22} />
          </span>
          <div>
            <p className="text-[15px] font-semibold">{f.title}</p>
            <p className="text-sm text-ink-2">{f.text}</p>
          </div>
        </div>
      ))}
    </section>
  )
}

function HowItWorks() {
  return (
    <section className="mx-auto grid max-w-[1440px] items-center gap-16 px-4 py-16 sm:px-12 lg:grid-cols-[560px_1fr] lg:gap-24 lg:px-16 lg:py-24">
      <div aria-hidden className="relative mx-auto h-[520px] w-full max-w-[560px] lg:h-[640px]">
        <div className="absolute top-8 right-0 size-[360px] rounded-full bg-placeholder lg:size-[440px]" />
        <div className="absolute top-[100px] right-[2%] size-7 rounded-full bg-terracotta lg:right-[12%]" />
        <img src={PHOTOS.giza} alt="" className="arch absolute top-20 left-[8%] h-[420px] w-[56%] object-cover lg:h-[520px]" />
        <img
          src={PHOTOS.philae}
          alt=""
          className="arch absolute top-[280px] left-[52%] h-[240px] w-[38%] border-8 border-canvas object-cover lg:top-[300px] lg:h-[300px]"
        />
        <div className="absolute top-[130px] left-0 flex flex-col gap-2">
          <span className="size-[18px] bg-terracotta" />
          <span className="size-[18px] bg-sand" />
          <span className="size-[18px] bg-nile" />
        </div>
        <p className="eyebrow absolute bottom-0 left-0 hidden leading-6 text-nile lg:block">
          Pyramids
          <br />
          Nile
          <br />
          Culture
          <br />
          Heritage
        </p>
      </div>
      <div>
        <Eyebrow>How it works</Eyebrow>
        <h2 className="mt-6 font-display text-[44px] leading-[1.1] sm:text-[64px] sm:leading-[72px]">
          Ancient lands,
          <br />
          <em>your own story.</em>
        </h2>
        <p className="mt-6 max-w-[520px] text-lg leading-relaxed text-ink-2">
          From the pyramids to the Red Sea, Egyptora turns a few choices into a complete journey you can keep changing.
        </p>
        <ol className="mt-8 border-b border-line-strong">
          {STEPS.map(([n, title, text]) => (
            <li key={n} className="flex gap-6 border-t border-line-strong py-5">
              <span className="w-16 shrink-0 font-display text-[40px] leading-[44px] text-terracotta">{n}</span>
              <div>
                <p className="text-lg font-semibold">{title}</p>
                <p className="mt-1 text-sm text-ink-2">{text}</p>
              </div>
            </li>
          ))}
        </ol>
        <ButtonLink to="/plan" size="lg" icon="arrowR" className="mt-8">
          Start planning
        </ButtonLink>
      </div>
    </section>
  )
}

function SectionHeader({
  eyebrow,
  title,
  italic,
  aside,
  action,
  dark = false,
}: {
  eyebrow: string
  title: string
  italic: string
  aside?: string
  action?: React.ReactNode
  dark?: boolean
}) {
  return (
    <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
      <div>
        <Eyebrow tone={dark ? 'light' : 'accent'}>{eyebrow}</Eyebrow>
        <h2 className={`mt-4 font-display text-[36px] leading-[1.15] sm:text-[44px] ${dark ? 'text-on-dark' : ''}`}>
          {title}
          <br />
          <em className={dark ? 'text-sand' : ''}>{italic}</em>
        </h2>
      </div>
      <div className="flex flex-col gap-4 lg:items-end">
        {aside && <p className={`max-w-[380px] lg:text-right ${dark ? 'text-on-dark-muted' : 'text-ink-2'}`}>{aside}</p>}
        {action}
      </div>
    </div>
  )
}

function Destinations() {
  const start = useStartPlan()
  return (
    <section id="destinations" className="bg-inverse">
      <div className="mx-auto max-w-[1440px] px-4 py-16 sm:px-12 lg:px-16 lg:py-24">
        <SectionHeader
          dark
          eyebrow="Destinations"
          title="Five cities,"
          italic="one journey."
          aside="Pick one city or all five. We plan the travel days between them."
          action={
            <ButtonLink to="/plan/destinations" variant="light" icon="arrowR">
              All destinations
            </ButtonLink>
          }
        />
        <div className="mt-12 flex snap-x overflow-x-auto rounded-[28px]">
          {COLUMNS.map((c, i) => (
            <button
              key={c.city}
              type="button"
              onClick={() => start({ cityNames: [c.match] })}
              className={`group relative flex h-[480px] min-w-[220px] flex-1 snap-start flex-col items-center justify-center gap-4 bg-cover bg-center text-on-dark lg:h-[600px] ${
                i > 0 ? 'border-l border-on-dark/35' : ''
              }`}
              style={{
                backgroundImage: `linear-gradient(180deg, rgba(23,18,13,.15), rgba(23,18,13,.55)), url("${c.photo}")`,
              }}
            >
              <span className="font-display text-[120px] leading-none transition-transform group-hover:-translate-y-1 lg:text-[150px]">{c.letter}</span>
              <span className="eyebrow">{c.city}</span>
              <span className="text-xs text-on-dark-muted">{c.note}</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}

function ReadyTrips() {
  const start = useStartPlan()
  const landing = useLanding()
  const trips = landing.data?.ready_trips ?? []
  if (landing.isSuccess && trips.length === 0) return null
  return (
    <section className="mx-auto max-w-[1440px] px-4 py-16 sm:px-12 lg:px-16 lg:py-24">
      <SectionHeader
        eyebrow="Ready-made trips"
        title="Start from a trip"
        italic="people love."
        aside="Every trip is a starting point — change anything after."
        action={
          <ButtonLink to="/shared/sample" variant="outline" icon="arrowR">
            See a sample trip
          </ButtonLink>
        }
      />
      <div className="mt-12 grid gap-8 md:grid-cols-3">
        {landing.isPending
          ? [0, 1, 2].map((i) => <div key={i} className="h-[440px] animate-pulse rounded-[20px] bg-muted" />)
          : trips.slice(0, 3).map((t) => (
              <ReadyTripCard
                key={t.id}
                trip={t}
                onUse={() =>
                  start({
                    cityIds: t.cities.map((c) => c.id),
                    interestIds: t.interests.map((i) => i.id),
                    days: t.days,
                    budget: t.budget_level,
                  })
                }
              />
            ))}
      </div>
    </section>
  )
}

function ReadyTripCard({ trip, onUse }: { trip: ReadyTrip; onUse: () => void }) {
  const cities = trip.cities.map((c) => c.name).join(', ')
  return (
    <article className="flex flex-col overflow-hidden rounded-[20px] border border-line bg-card shadow-card">
      <img src={trip.image_url || cityPhoto(trip.cities[trip.cities.length > 1 ? 1 : 0]?.name)} alt="" className="h-[240px] w-full object-cover lg:h-[260px]" />
      <div className="flex flex-1 flex-col p-6">
        <p className="eyebrow text-terracotta">
          {trip.days} days · {cities}
        </p>
        <h3 className="mt-3 font-display text-2xl">{trip.title}</h3>
        <p className="mt-3 text-sm text-ink-2">{trip.summary}</p>
        <div className="mt-auto flex items-center justify-between pt-5">
          <span className="text-xs text-ink-4">Plan it in a minute</span>
          <Button variant="outline" size="sm" icon="arrowR" onClick={onUse}>
            Use this plan
          </Button>
        </div>
      </div>
    </article>
  )
}

function OfferBanner() {
  return (
    <section className="mx-auto max-w-[1440px] px-4 pb-16 sm:px-12 lg:px-16 lg:pb-24">
      <div
        className="flex min-h-[420px] flex-col justify-center gap-10 rounded-[28px] bg-cover bg-center p-8 sm:p-16 lg:flex-row lg:items-center lg:justify-between"
        style={{
          backgroundImage: `linear-gradient(90deg, rgba(23,18,13,.82), rgba(23,18,13,.05)), url("${NILE_PHOTO}")`,
        }}
      >
        <div className="max-w-[520px]">
          <Eyebrow tone="light">Hotels from verified companies</Eyebrow>
          <h2 className="mt-5 font-display text-[44px] leading-[1.1] text-on-dark sm:text-[64px] sm:leading-[72px]">
            One hotel,
            <br />
            <em className="text-sand">every offer.</em>
          </h2>
          <p className="mt-5 text-lg text-on-dark-muted">Several companies sell the same rooms. We show the lowest price and the best value side by side.</p>
          <ButtonLink to="/hotels" variant="light" size="lg" icon="arrowR" className="mt-8">
            Search hotels
          </ButtonLink>
        </div>
        <OfferOfTheWeek />
      </div>
    </section>
  )
}

const BOARD: Record<FeaturedOffer['board'], string> = {
  room_only: 'room only',
  breakfast: 'breakfast',
  half_board: 'half board',
  all_inclusive: 'all inclusive',
}

/** The real offer of the week from GET /landing; a generic card until a company has a live offer. */
function OfferOfTheWeek() {
  const offer = useLanding().data?.featured_offer
  if (!offer) {
    return (
      <div className="w-full max-w-[340px] rounded-[20px] bg-card p-6 shadow-float">
        <span className="rounded-full bg-nile-soft px-2 py-1 text-xs font-medium text-nile-strong">Best value</span>
        <p className="mt-3 font-display text-2xl">A Nile-view room</p>
        <p className="mt-3 text-sm text-ink-3">
          Compared across <span className="font-semibold text-ink">every verified company</span> that sells it.
        </p>
      </div>
    )
  }
  const details = [offer.city_name, BOARD[offer.board], offer.free_cancellation && 'free cancellation'].filter(Boolean).join(' · ')
  return (
    <Link
      to={`/hotels?hotel=${offer.hotel_id}`}
      className="block w-full max-w-[360px] overflow-hidden rounded-[20px] bg-card shadow-float transition-transform hover:-translate-y-0.5"
    >
      <img src={hotelPhoto(offer.hotel_id, offer.hotel_image_url)} alt="" className="h-36 w-full object-cover" />
      <div className="p-6">
        <div className="flex items-center justify-between gap-3">
          <span className="eyebrow text-terracotta">Offer of the week</span>
          {offer.is_best_value && <span className="rounded-full bg-nile-soft px-2 py-1 text-xs font-medium text-nile-strong">Best value</span>}
        </div>
        <p className="mt-3 font-display text-2xl leading-tight">{offer.hotel_name}</p>
        <p className="mt-1.5 text-sm text-ink-2">
          {offer.room_type} · {details}
        </p>
        <div className="mt-4 flex items-end justify-between gap-3 border-t border-line pt-4">
          <div>
            <p className="text-xs text-ink-4">from {offer.company.name}</p>
            <p className="font-display text-[28px] leading-none">
              {formatEgp(offer.price_per_night)}
              <span className="font-sans text-sm text-ink-3"> /night</span>
            </p>
          </div>
          {offer.saving_per_night > 0 && (
            <p className="text-right text-xs text-ink-3">
              <span className="block text-sm font-semibold text-nile-strong">save {formatNumber(offer.saving_per_night)}</span>
              vs {offer.offers_count} offers
            </p>
          )}
        </div>
      </div>
    </Link>
  )
}

function ScanSection() {
  return (
    <section className="bg-muted">
      <div className="mx-auto grid max-w-[1440px] items-center gap-14 px-4 py-16 sm:px-12 lg:grid-cols-[600px_1fr] lg:gap-24 lg:px-16 lg:py-24">
        <div className="relative">
          <img src={SCAN_PHOTO} alt="A traveler pointing a phone at a temple wall" className="aspect-[15/14] w-full rounded-[28px] object-cover" />
          <div className="absolute right-4 bottom-4 w-[280px] rounded-[20px] bg-card p-6 shadow-float sm:right-8 sm:bottom-8">
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-nile-soft px-2 py-1 text-xs font-medium text-nile-strong">98% match</span>
              <span className="text-xs text-ink-4">Luxor</span>
            </div>
            <p className="mt-2 font-display text-2xl">Karnak Temple</p>
            <p className="mt-2 text-sm text-ink-2">Built and expanded over 2,000 years, Karnak is the largest temple complex of ancient Egypt.</p>
          </div>
        </div>
        <div>
          <Eyebrow>Monument recognition</Eyebrow>
          <h2 className="mt-6 font-display text-[44px] leading-[1.1] sm:text-[64px] sm:leading-[72px]">
            Point your camera.
            <br />
            <em>Hear the story.</em>
          </h2>
          <p className="mt-6 max-w-[520px] text-lg leading-relaxed text-ink-2">
            Take a photo of a major monument and Egyptora tells you what it is, when it was built and why it matters. Ask a follow-up — answers come only from
            verified sources.
          </p>
          <ul className="mt-6 space-y-3">
            {['Recognises Egypt’s best-known monuments', 'Answers only from verified history', 'Works in Arabic and English'].map((t) => (
              <li key={t} className="flex items-center gap-3">
                <Icon name="check" size={20} className="text-nile" />
                {t}
              </li>
            ))}
          </ul>
          <ButtonLink to="/scan" variant="outline" size="lg" icon="camera" className="mt-8">
            Try the scanner
          </ButtonLink>
        </div>
      </div>
    </section>
  )
}

function Partners() {
  const points: [IconName, string, string][] = [
    ['send', 'Publish offers in minutes', 'Rooms, prices and dates from one simple form'],
    ['chart', 'See your market position', 'Know where you rank against other companies'],
    ['trendDown', 'Get undercut alerts', 'Hear when a competitor drops their price'],
  ]
  return (
    <section className="bg-nile">
      <div className="mx-auto flex max-w-[1440px] flex-col gap-12 px-4 py-16 sm:px-12 lg:flex-row lg:items-center lg:justify-between lg:px-16 lg:py-24">
        <div>
          <Eyebrow tone="light">For tourism companies</Eyebrow>
          <h2 className="mt-5 max-w-[640px] font-display text-[36px] leading-[1.15] text-on-dark sm:text-[44px]">
            Reach travelers who already know where they are going.
          </h2>
          <ButtonLink to="/partner/sign-up" variant="light" size="lg" icon="arrowR" className="mt-8">
            Become a partner
          </ButtonLink>
        </div>
        <ul className="space-y-6">
          {points.map(([icon, title, text]) => (
            <li key={title} className="flex items-center gap-4">
              <span className="grid size-11 place-items-center rounded-full bg-white/12 text-on-dark">
                <Icon name={icon} size={20} />
              </span>
              <span>
                <span className="block font-semibold text-on-dark">{title}</span>
                <span className="text-sm text-on-dark-muted">{text}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
      <p className="sr-only">
        <Link to="/partner/sign-up">Partner sign up</Link>
      </p>
    </section>
  )
}

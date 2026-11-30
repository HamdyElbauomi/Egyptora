import { useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useAddReview, useCompany, useCompanyOffers, useCompanyReviews } from '@/api/hotels'
import { useAuth } from '@/auth/AuthProvider'
import { PublicFooter, PublicNav } from '@/components/layout/PublicNav'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { TextArea } from '@/components/ui/fields'
import { PageLoader } from '@/components/ui/Spinner'
import { StarInput } from '@/components/ui/Stars'
import { useToast } from '@/components/ui/Toast'
import { formatEgp, initials, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { ReviewList } from './ReviewList'

/** T16 · Public page of a travel company: trust score, its live offers and traveler reviews. */
export function CompanyPage() {
  const id = Number(useParams().companyId)
  const company = useCompany(id)
  const offers = useCompanyOffers(id)
  const [page, setPage] = useState(1)
  const reviews = useCompanyReviews(id, page)
  const { session } = useAuth()

  if (company.isPending)
    return (
      <Shell>
        <PageLoader />
      </Shell>
    )
  if (company.isError)
    return (
      <Shell>
        <div className="py-16">
          <ErrorState title="Company not found" action={<ButtonLink to="/">Go home</ButtonLink>}>
            It may no longer be on Egyptora.
          </ErrorState>
        </div>
      </Shell>
    )

  const c = company.data
  const live = offers.data ?? []
  const cities = new Set(live.map((o) => o.city_name)).size
  const trust = c.trust_score ?? null

  return (
    <Shell>
      <section className="bg-muted">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-8 px-4 py-12 sm:px-12 lg:px-24">
          <span className="grid size-28 shrink-0 place-items-center rounded-full bg-terracotta font-display text-[40px] text-on-dark">{initials(c.name)}</span>
          <div className="min-w-0 flex-1">
            <h1 className="flex flex-wrap items-center gap-3 font-display text-[44px] leading-tight sm:text-[64px]">
              {c.name}
              <span className="rounded-full bg-nile-soft px-2.5 py-1 font-sans text-xs text-nile-strong">Verified</span>
            </h1>
            <p className="mt-2 text-ink-2">
              {['Licensed tour operator', c.city, c.years_active ? `${plural(c.years_active, 'year')} in business` : null].filter(Boolean).join(' · ')}
            </p>
            <dl className="mt-5 flex flex-wrap gap-10">
              <Stat value={trust ? `★ ${trust.toFixed(1)}` : '—'} label={plural(c.reviews_count, 'review')} />
              <Stat value={String(live.length)} label="live offers" />
              <Stat value={String(cities)} label={cities === 1 ? 'city served' : 'cities served'} />
            </dl>
          </div>
          <TrustRing score={trust} />
        </div>
      </section>

      <div className="mx-auto grid max-w-[1440px] grid-cols-[minmax(0,1fr)] gap-10 px-4 py-12 sm:px-12 lg:grid-cols-2 lg:px-24">
        <section>
          <h2 className="font-display text-[32px]">Offers</h2>
          {live.length === 0 ? (
            <p className="mt-5 text-ink-2">No live offers right now.</p>
          ) : (
            <ul className="mt-5 space-y-3">
              {live.map((o) => (
                <li key={o.offer_id}>
                  <Link
                    to={`/hotels/${o.hotel_id}`}
                    className="flex items-center gap-4 rounded-[20px] border border-line bg-card p-2.5 pr-5 hover:border-line-strong"
                  >
                    <img src={hotelPhoto(o.hotel_id, o.hotel_image_url)} alt="" className="h-[60px] w-20 shrink-0 rounded-xl object-cover" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">
                        {o.hotel_name} {o.hotel_stars ? '★'.repeat(o.hotel_stars) : ''}
                      </span>
                      <span className="block truncate text-sm text-ink-3">{[o.city_name, o.room_type, BOARD[o.board]].join(' · ')}</span>
                    </span>
                    <span className="shrink-0 font-medium">
                      {formatEgp(o.price_per_night)} <span className="text-xs font-normal text-ink-3">/ night</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h2 className="font-display text-[32px]">What travelers say</h2>
          <div className="mt-5 rounded-[20px] border border-line bg-card p-6">
            {reviews.isPending ? <PageLoader /> : reviews.isError ? null : <ReviewList reviews={reviews.data.data} />}
            {reviews.data && reviews.data.total > reviews.data.limit && (
              <div className="mt-4 flex gap-3">
                <Button size="sm" variant="outline" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>
                  Newer
                </Button>
                <Button size="sm" variant="outline" disabled={page * reviews.data.limit >= reviews.data.total} onClick={() => setPage((p) => p + 1)}>
                  Older
                </Button>
              </div>
            )}
          </div>
          {session?.role === 'traveler' && (
            <div className="mt-5">
              <WriteReview companyId={id} />
            </div>
          )}
        </section>
      </div>
    </Shell>
  )
}

const BOARD: Record<string, string> = { room_only: 'Room only', breakfast: 'Breakfast', half_board: 'Half board', all_inclusive: 'All inclusive' }

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-canvas">
      <PublicNav />
      {children}
      <PublicFooter />
    </div>
  )
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div>
      <dt className="sr-only">{label}</dt>
      <dd className="font-display text-[32px] leading-none">{value}</dd>
      <dd className="mt-1 text-xs text-ink-3">{label}</dd>
    </div>
  )
}

/** The trust score (0–5) as a ring out of 100, like the design. */
function TrustRing({ score }: { score: number | null }) {
  const value = score === null ? 0 : Math.round((score / 5) * 100)
  const r = 54
  const circle = 2 * Math.PI * r
  return (
    <div className="w-[260px] rounded-[24px] bg-card p-6 text-center shadow-card">
      <svg viewBox="0 0 128 128" className="mx-auto size-32" aria-hidden>
        <circle cx="64" cy="64" r={r} fill="none" stroke="var(--color-track)" strokeWidth="8" />
        <circle
          cx="64"
          cy="64"
          r={r}
          fill="none"
          stroke="var(--color-nile)"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={`${(value / 100) * circle} ${circle}`}
          transform="rotate(-90 64 64)"
        />
        <text x="64" y="76" textAnchor="middle" className="fill-ink font-display text-[36px]">
          {score === null ? '—' : value}
        </text>
      </svg>
      <p className="mt-2 font-medium">Trust score</p>
      <p className="mt-1 text-xs text-ink-3">Starts from our checks, then follows traveler reviews.</p>
    </div>
  )
}

function WriteReview({ companyId }: { companyId: number }) {
  const add = useAddReview(companyId)
  const queryClient = useQueryClient()
  const toast = useToast()
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [done, setDone] = useState(false)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!rating) return
    add.mutate(
      { rating, comment: comment.trim() || null },
      {
        onSuccess: () => {
          setDone(true)
          toast('Thanks for your review')
          void queryClient.invalidateQueries({ queryKey: ['company', companyId] })
          void queryClient.invalidateQueries({ queryKey: ['company-reviews', companyId] })
        },
        onError: (err) => toast(err.message, 'error'),
      },
    )
  }

  if (done)
    return (
      <p className="rounded-[22px] bg-nile-soft p-5 text-[15px] text-nile-strong">
        Thanks — your review helps other travelers and updates this company’s trust score.
      </p>
    )

  return (
    <form id="review" onSubmit={submit} className="scroll-mt-24 rounded-[22px] border border-line bg-card p-6">
      <h2 className="font-bold">Rate your stay</h2>
      <p className="mt-1 text-sm text-ink-2">For travelers whose paid stay with this company has ended. One review per stay.</p>
      <div className="mt-4">
        <StarInput value={rating} onChange={setRating} />
      </div>
      <div className="mt-4">
        <TextArea label="What was it like? (optional)" maxLength={2000} value={comment} onChange={(e) => setComment(e.target.value)} />
      </div>
      <Button type="submit" className="mt-4 w-full" loading={add.isPending} disabled={!rating}>
        Post review
      </Button>
    </form>
  )
}

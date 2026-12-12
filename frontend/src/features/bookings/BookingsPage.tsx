import { Link } from 'react-router-dom'
import { useMyBookings } from '@/api/bookings'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { formatDateRange, formatDeadline, formatEgp, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { STATUS } from './status'

/** My bookings: every stay the traveler asked for, soonest first, with what to do next. */
export function BookingsPage() {
  const bookings = useMyBookings()
  const list = bookings.data ?? []
  const toPay = list.filter((b) => b.status === 'confirmed').length

  return (
    <div className="mx-auto max-w-[1100px]">
      <Eyebrow>Bookings</Eyebrow>
      <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
        <h1 className="font-display text-[44px] leading-tight sm:text-[52px]">My bookings</h1>
        {toPay > 0 && <p className="rounded-full bg-terracotta-soft px-4 py-2 text-sm text-terracotta-strong">{plural(toPay, 'booking')} ready to pay</p>}
      </div>
      {bookings.isPending ? (
        <PageLoader />
      ) : bookings.isError ? (
        <ErrorState title="We couldn’t load your bookings" action={<Button onClick={() => bookings.refetch()}>Try again</Button>} />
      ) : list.length === 0 ? (
        <div className="mt-8 rounded-[24px] border border-dashed border-line-strong p-12 text-center">
          <Icon name="bed" size={32} className="mx-auto text-ink-3" />
          <p className="mt-4 font-display text-2xl">No bookings yet</p>
          <p className="mt-2 text-ink-2">Find a hotel, compare the companies that sell it and send a request.</p>
          <ButtonLink to="/hotels" icon="arrowR" className="mt-6">
            Search hotels
          </ButtonLink>
        </div>
      ) : (
        <ul className="mt-8 space-y-3">
          {list.map((b) => {
            const s = STATUS[b.status]
            return (
              <li key={b.id}>
                <Link
                  to={`/bookings/${b.id}`}
                  className="flex flex-wrap items-center gap-5 rounded-[20px] border border-line bg-card p-3 pr-6 hover:border-line-strong sm:flex-nowrap"
                >
                  <img src={hotelPhoto(b.hotel_id)} alt="" className="h-20 w-28 shrink-0 rounded-xl object-cover" />
                  <div className="min-w-0 flex-1">
                    <p className="text-lg font-medium">{b.hotel_name}</p>
                    <p className="mt-1 text-sm text-ink-2">
                      {[b.city_name, formatDateRange(b.check_in, b.check_out), plural(b.nights, 'night'), b.company_name].join(' · ')}
                    </p>
                    {b.status === 'confirmed' && b.expires_at && (
                      <p className="mt-1 text-sm font-medium text-terracotta-strong">Pay by {formatDeadline(b.expires_at)}</p>
                    )}
                  </div>
                  <span className={`rounded-full px-3 py-1 text-xs font-medium ${s.cls}`}>{s.label}</span>
                  <span className="w-28 text-right font-medium">{formatEgp(b.total_price)}</span>
                </Link>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { useBooking, useCancelBooking, useStartPayment, type Booking } from '@/api/bookings'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { formatDate, formatDeadline, formatEgp, plural } from '@/lib/format'
import { hotelPhoto } from '@/lib/photos'
import { ConfirmDialog } from '../trips/edit/ConfirmDialog'
import { STATUS } from './status'

const BOARD: Record<string, string> = { room_only: 'Room only', breakfast: 'Breakfast', half_board: 'Half board', all_inclusive: 'All inclusive' }

/** One booking: where it stands, the stay, the price, and Pay or Cancel. */
export function BookingPage() {
  const id = Number(useParams().bookingId)
  const booking = useBooking(id)
  if (booking.isPending) return <PageLoader label="Loading the booking…" />
  if (booking.isError) {
    const missing = booking.error instanceof ApiError && booking.error.status === 404
    return <ErrorState title={missing ? 'Booking not found' : 'We couldn’t load this booking'} action={<ButtonLink to="/bookings">My bookings</ButtonLink>} />
  }
  return <BookingView booking={booking.data} />
}

function BookingView({ booking: b }: { booking: Booking }) {
  const toast = useToast()
  const pay = useStartPayment(b.id)
  const cancel = useCancelBooking(b.id)
  const [asking, setAsking] = useState(false)
  const s = STATUS[b.status]
  const [today] = useState(() => new Date().toISOString().slice(0, 10))
  const refundable = b.free_cancellation_until !== null && b.free_cancellation_until >= today
  const checkOut = addDays(b.check_in, b.nights)
  const canReview = b.status === 'paid' && checkOut <= today

  const startPay = () =>
    pay.mutate(undefined, {
      onSuccess: (p) => {
        if (!p.checkout_url) return toast('The payment couldn’t start', 'error')
        if (p.provider === 'fake') window.location.assign(new URL(p.checkout_url).pathname)
        else window.location.assign(p.checkout_url)
      },
      onError: (err) => toast(err.message, 'error'),
    })

  const doCancel = () =>
    cancel.mutate(
      { reason: null, accept_no_refund: b.status === 'paid' && !refundable },
      {
        onSuccess: (x) => {
          setAsking(false)
          toast(x.payments.some((p) => p.status === 'refunded') ? 'Cancelled — your payment is refunded' : 'Booking cancelled')
        },
        onError: (err) => toast(err.message, 'error'),
      },
    )

  const steps = [
    { label: 'Request sent', at: b.created_at, done: true },
    { label: b.status === 'rejected' ? 'Not available' : 'Company confirmed', at: b.confirmed_at, done: Boolean(b.confirmed_at) || b.status === 'rejected' },
    { label: 'Paid', at: b.paid_at, done: Boolean(b.paid_at) },
  ]

  return (
    <div className="mx-auto max-w-[1100px]">
      <Link to="/bookings" className="flex items-center gap-2 text-sm text-ink-2 hover:text-ink">
        <Icon name="arrowL" size={18} /> My bookings
      </Link>
      <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_360px]">
        <section>
          <span className={`rounded-full px-3 py-1 text-xs font-medium ${s.cls}`}>{s.label}</span>
          <h1 className="mt-4 font-display text-[40px] leading-tight sm:text-[48px]">{b.hotel_name}</h1>
          <p className="mt-2 text-ink-2">
            {b.city_name} · booking #{b.id} with{' '}
            <Link to={`/companies/${b.company_id}`} className="text-terracotta hover:text-terracotta-strong">
              {b.company_name}
            </Link>
          </p>
          <p className="mt-5 rounded-2xl bg-muted px-5 py-4 text-[15px]">
            {s.text}
            {b.status === 'pending' && b.expires_at && (
              <span className="mt-1 block text-ink-2">The company answers by {formatDeadline(b.expires_at)} (Egypt time), or the request expires.</span>
            )}
            {b.status === 'confirmed' && b.expires_at && (
              <span className="mt-1 block font-medium">Pay by {formatDeadline(b.expires_at)} (Egypt time) to keep the room.</span>
            )}
            {b.reject_reason && <span className="mt-1 block text-ink-2">Reason: {b.reject_reason}</span>}
            {b.status === 'expired' && b.cancel_reason && <span className="mt-1 block text-ink-2">{b.cancel_reason}.</span>}
            {b.status === 'cancelled' && (b.cancelled_by === 'company' || b.cancelled_by === 'admin') && (
              <span className="mt-1 block text-ink-2">
                {b.cancelled_by === 'company' ? b.company_name : 'The Egyptora team'} cancelled it
                {b.cancel_reason ? `: ${b.cancel_reason}` : ''}.{b.paid_at ? ' Your payment is refunded in full.' : ''}
              </span>
            )}
          </p>
          {canReview && (
            <p className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-card px-5 py-4 text-[15px]">
              Your stay has ended. How was it?
              <Link to={`/companies/${b.company_id}#review`} className="font-medium text-terracotta hover:text-terracotta-strong">
                Rate {b.company_name}
              </Link>
            </p>
          )}

          <ol className="mt-6 flex flex-wrap gap-x-8 gap-y-3">
            {steps.map((st) => (
              <li key={st.label} className="flex items-center gap-2.5 text-sm">
                <span className={`grid size-6 place-items-center rounded-full ${st.done ? 'bg-nile text-white' : 'border-[1.5px] border-line-strong'}`}>
                  {st.done && <Icon name="check" size={13} />}
                </span>
                <span>
                  <span className={st.done ? 'font-medium' : 'text-ink-3'}>{st.label}</span>
                  {st.at && <span className="block text-xs text-ink-3">{formatDate(st.at.slice(0, 10))}</span>}
                </span>
              </li>
            ))}
          </ol>

          <div className="mt-8 overflow-hidden rounded-[20px] border border-line bg-card">
            <img src={hotelPhoto(b.hotel_id)} alt="" className="h-44 w-full object-cover" />
            <dl className="grid gap-x-6 gap-y-4 p-6 text-sm sm:grid-cols-3">
              {[
                ['Check-in', formatDate(b.check_in, true)],
                ['Check-out', formatDate(b.check_out, true)],
                ['Nights', String(b.nights)],
                ['Room', `${b.room_type} × ${b.rooms}`],
                ['Board', BOARD[b.board] ?? b.board],
                ['Guests', `${b.guests} · ${b.guest_name}`],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="text-xs text-ink-3">{k}</dt>
                  <dd className="mt-1 font-medium">{v}</dd>
                </div>
              ))}
            </dl>
            {b.note && <p className="border-t border-line px-6 py-4 text-sm text-ink-2">Your note: {b.note}</p>}
          </div>
        </section>

        <aside className="space-y-4">
          <div className="rounded-[20px] border border-line bg-card p-6">
            <p className="text-sm text-ink-2">Total</p>
            <p className="mt-2 font-display text-[40px] leading-none">{formatEgp(b.total_price)}</p>
            <p className="mt-2 text-xs text-ink-3">
              {formatEgp(b.price_per_night)} × {plural(b.nights, 'night')} × {plural(b.rooms, 'room')}
            </p>
            <p className="mt-4 flex gap-2 border-t border-line pt-4 text-sm text-ink-2">
              <Icon name={b.free_cancellation ? 'check' : 'alert'} size={16} className="mt-0.5 shrink-0" />
              {b.free_cancellation_until ? `Free cancellation until ${formatDate(b.free_cancellation_until, true)}.` : 'Can’t be refunded once paid.'}
            </p>
            {b.can_pay && (
              <Button size="lg" variant="accent" icon="arrowR" loading={pay.isPending} onClick={startPay} className="mt-5 w-full">
                Pay {formatEgp(b.total_price)}
              </Button>
            )}
            {b.can_cancel && (
              <Button variant="ghost" size="sm" onClick={() => setAsking(true)} className="mt-3 w-full justify-center text-danger">
                Cancel booking
              </Button>
            )}
          </div>
          {b.payments.length > 0 && (
            <div className="rounded-[20px] border border-line bg-card p-6 text-sm">
              <p className="font-medium">Payments</p>
              <ul className="mt-3 space-y-2">
                {b.payments.map((p) => (
                  <li key={p.id} className="flex justify-between text-ink-2">
                    <span>
                      {formatDate(p.created_at.slice(0, 10))} · {p.provider === 'fake' ? 'test card' : p.provider}
                    </span>
                    <span className="capitalize">{p.status}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {b.trip_id && (
            <ButtonLink to={`/trips/${b.trip_id}`} variant="outline" icon="arrowR" className="w-full">
              Back to the trip
            </ButtonLink>
          )}
        </aside>
      </div>

      <ConfirmDialog
        open={asking}
        onClose={() => setAsking(false)}
        title="Cancel this booking?"
        confirmLabel="Cancel booking"
        busy={cancel.isPending}
        onConfirm={doCancel}
      >
        {b.status !== 'paid'
          ? 'Nothing has been paid, so cancelling is free.'
          : refundable
            ? `You’ll get ${formatEgp(b.total_price)} back.`
            : 'Free cancellation has ended, so this payment won’t be refunded.'}
      </ConfirmDialog>
    </div>
  )
}

/** "2026-12-01" plus n days, as "YYYY-MM-DD". */
function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

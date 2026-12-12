import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useCompanyBookings, useDecideBooking, type Booking, type BookingStatus } from '@/api/bookings'
import { StaffCancelDialog } from '@/features/bookings/StaffCancelDialog'
import { Button } from '@/components/ui/Button'
import { Dialog } from '@/components/ui/Dialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { TextField } from '@/components/ui/TextField'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { formatDate, formatDateRange, formatDeadline, formatEgp, plural } from '@/lib/format'

const TABS: { key: BookingStatus | 'all'; label: string }[] = [
  { key: 'pending', label: 'To answer' },
  { key: 'confirmed', label: 'Waiting for payment' },
  { key: 'paid', label: 'Paid' },
  { key: 'all', label: 'All' },
]

const STATUS: Record<BookingStatus, { label: string; cls: string }> = {
  pending: { label: 'New request', cls: 'bg-gold-soft text-ink' },
  confirmed: { label: 'Confirmed · not paid', cls: 'bg-muted text-ink-2' },
  paid: { label: 'Paid', cls: 'bg-nile-soft text-nile-strong' },
  rejected: { label: 'Rejected', cls: 'bg-muted text-ink-3' },
  cancelled: { label: 'Cancelled', cls: 'bg-muted text-ink-3' },
  expired: { label: 'Expired', cls: 'bg-muted text-ink-3' },
}

/** Today in Egypt, as YYYY-MM-DD (check_out is compared as text) */
const today = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date())

const BOARD: Record<string, string> = { room_only: 'Room only', breakfast: 'Breakfast', half_board: 'Half board', all_inclusive: 'All inclusive' }

/** C7 · Booking requests: confirm you have the room (the traveler then pays) or say why you can't. */
export function BookingsPage() {
  const [params, setParams] = useSearchParams()
  const tab = (params.get('status') as BookingStatus | 'all' | null) ?? 'pending'
  const [page, setPage] = useState(1)
  const list = useCompanyBookings(tab === 'all' ? undefined : tab, page)
  const [rejecting, setRejecting] = useState<Booking | null>(null)
  const [cancelling, setCancelling] = useState<Booking | null>(null)

  return (
    <>
      <h1 className="font-display text-[36px] leading-tight sm:text-[48px]">Booking requests</h1>
      <p className="mt-1.5 text-[15px] text-ink-2">Confirm only when you have the room for those dates. The traveler pays after you confirm.</p>

      <div className="mt-6 flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            aria-pressed={tab === t.key}
            onClick={() => {
              setParams({ status: t.key }, { replace: true })
              setPage(1)
            }}
            className={`rounded-full border px-4 py-2 text-sm ${tab === t.key ? 'border-inverse bg-inverse text-on-dark' : 'border-line-strong bg-card hover:border-line-muted'}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="mt-6">
        {list.isPending ? (
          <PageLoader />
        ) : list.isError ? (
          <ErrorState title="We couldn’t load bookings" action={<Button onClick={() => list.refetch()}>Try again</Button>} />
        ) : list.data.data.length === 0 ? (
          <p className="rounded-[20px] border border-dashed border-line-strong p-12 text-center text-ink-2">
            {tab === 'pending' ? 'No requests waiting. New ones also arrive by email.' : 'Nothing here yet.'}
          </p>
        ) : (
          <ul className="space-y-3">
            {list.data.data.map((b) => (
              <BookingRow key={b.id} booking={b} onReject={() => setRejecting(b)} onCancel={() => setCancelling(b)} />
            ))}
          </ul>
        )}
        {list.data && list.data.total > list.data.limit && (
          <div className="mt-5 flex justify-center gap-3">
            <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <Button variant="outline" size="sm" disabled={page * list.data.limit >= list.data.total} onClick={() => setPage((p) => p + 1)}>
              Next
            </Button>
          </div>
        )}
      </div>
      <RejectDialog booking={rejecting} onClose={() => setRejecting(null)} />
      <StaffCancelDialog booking={cancelling} who="company" onClose={() => setCancelling(null)} />
    </>
  )
}

function BookingRow({ booking: b, onReject, onCancel }: { booking: Booking; onReject: () => void; onCancel: () => void }) {
  const decide = useDecideBooking()
  const toast = useToast()
  const s = STATUS[b.status]
  return (
    <li className="grid gap-4 rounded-[20px] border border-line bg-card p-5 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{b.hotel_name}</span>
          <span className={`rounded-full px-2.5 py-0.5 text-xs ${s.cls}`}>{s.label}</span>
          <span className="text-xs text-ink-3">
            #{b.id} · asked {formatDate(b.created_at.slice(0, 10))}
          </span>
          {b.status === 'pending' && b.expires_at && (
            <span className="text-xs font-medium text-terracotta-strong">Answer by {formatDeadline(b.expires_at)}</span>
          )}
          {b.status === 'confirmed' && b.expires_at && <span className="text-xs text-ink-3">Pay by {formatDeadline(b.expires_at)}</span>}
        </p>
        <p className="mt-1.5 text-sm text-ink-2">
          {[formatDateRange(b.check_in, b.check_out), plural(b.nights, 'night'), `${b.room_type} × ${b.rooms}`, BOARD[b.board], plural(b.guests, 'guest')].join(
            ' · ',
          )}
        </p>
        <p className="mt-1 text-sm text-ink-2">
          {b.guest_name} ·{' '}
          <a href={`tel:${b.guest_phone}`} className="text-terracotta hover:underline">
            {b.guest_phone}
          </a>
          {b.note && <span className="text-ink-3"> · “{b.note}”</span>}
        </p>
        {b.reject_reason && <p className="mt-1 text-xs text-ink-3">Reason given: {b.reject_reason}</p>}
        {b.status === 'cancelled' && b.cancel_reason && (
          <p className="mt-1 text-xs text-ink-3">
            {b.cancelled_by === 'traveler' ? 'Traveler’s reason' : b.cancelled_by === 'admin' ? 'Cancelled by Egyptora' : 'Your reason'}: {b.cancel_reason}
          </p>
        )}
      </div>
      <div className="flex items-center gap-3 md:justify-end">
        <p className="mr-2 text-right">
          <span className="block font-display text-2xl leading-none">{formatEgp(b.total_price)}</span>
          <span className="text-xs text-ink-3">{formatEgp(b.price_per_night)} / night</span>
        </p>
        {b.status === 'pending' && (
          <>
            <Button variant="outline" size="sm" onClick={onReject}>
              Can’t take it
            </Button>
            <Button
              size="sm"
              icon="check"
              loading={decide.isPending}
              onClick={() =>
                decide.mutate(
                  { id: b.id, decision: 'confirm' },
                  { onSuccess: () => toast('Confirmed — the traveler can pay now'), onError: (err) => toast(err.message, 'error') },
                )
              }
            >
              Confirm
            </Button>
          </>
        )}
        {b.status === 'confirmed' && (
          <Button variant="ghost" size="sm" onClick={onReject}>
            Withdraw
          </Button>
        )}
        {b.status === 'paid' && b.check_out > today() && (
          <Button variant="ghost" size="sm" onClick={onCancel}>
            Cancel &amp; refund
          </Button>
        )}
      </div>
    </li>
  )
}

function RejectDialog({ booking, onClose }: { booking: Booking | null; onClose: () => void }) {
  const decide = useDecideBooking()
  const toast = useToast()
  const [reason, setReason] = useState('')
  return (
    <Dialog
      open={booking !== null}
      onClose={onClose}
      title="Can’t take this booking?"
      description="The traveler gets an email with your reason and can book another company."
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Back
          </Button>
          <Button
            loading={decide.isPending}
            disabled={reason.trim().length < 2}
            onClick={() =>
              booking &&
              decide.mutate(
                { id: booking.id, decision: 'reject', reason: reason.trim() },
                {
                  onSuccess: () => {
                    toast('The traveler has been told')
                    setReason('')
                    onClose()
                  },
                  onError: (err) => toast(err.message, 'error'),
                },
              )
            }
          >
            Send
          </Button>
        </>
      }
    >
      <TextField label="Reason" placeholder="Fully booked on these dates" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} />
    </Dialog>
  )
}

import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAdminBookings, useRefundsDue, useRetryRefund, type Booking, type BookingStatus } from '@/api/bookings'
import { useToast } from '@/components/ui/Toast'
import { StaffCancelDialog } from '@/features/bookings/StaffCancelDialog'
import { Button } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { PageLoader } from '@/components/ui/Spinner'
import { formatDate, formatDateRange, formatEgp, plural } from '@/lib/format'
import { card } from './styles'
import { AdminHeader, Tabs } from './ui'

type Tab = BookingStatus | 'all'

const STATUS: Record<BookingStatus, string> = {
  pending: 'bg-gold-soft text-ink',
  confirmed: 'bg-terracotta-soft text-terracotta-strong',
  paid: 'bg-nile-soft text-nile-strong',
  rejected: 'bg-muted text-ink-3',
  cancelled: 'bg-muted text-ink-3',
  expired: 'bg-muted text-ink-3',
}

/** A8 · Every booking across companies, newest first. */
export function BookingsPage() {
  const [params, setParams] = useSearchParams()
  const tab = (params.get('status') as Tab | null) ?? 'all'
  const [page, setPage] = useState(1)
  const list = useAdminBookings(tab === 'all' ? undefined : tab, page)
  const [cancelling, setCancelling] = useState<Booking | null>(null)

  return (
    <>
      <AdminHeader title="Bookings" subtitle="Requests travelers sent to companies, and where each one stands." />
      <RefundsDue />
      <div className="mt-6">
        <Tabs<Tab>
          value={tab}
          onChange={(v) => {
            setParams({ status: v }, { replace: true })
            setPage(1)
          }}
          items={[
            { value: 'all', label: 'All' },
            { value: 'pending', label: 'Waiting for company' },
            { value: 'confirmed', label: 'Waiting for payment' },
            { value: 'paid', label: 'Paid' },
            { value: 'cancelled', label: 'Cancelled' },
            { value: 'expired', label: 'Expired' },
            { value: 'rejected', label: 'Rejected' },
          ]}
        />
      </div>
      <div className={`${card} mt-5 overflow-x-auto`}>
        {list.isPending ? (
          <PageLoader />
        ) : list.isError ? (
          <ErrorState title="We couldn’t load bookings" action={<Button onClick={() => list.refetch()}>Try again</Button>} />
        ) : list.data.data.length === 0 ? (
          <p className="p-10 text-center text-ink-2">No bookings here.</p>
        ) : (
          <table className="w-full min-w-[860px] text-left text-sm">
            <thead className="text-xs text-ink-3 uppercase">
              <tr className="border-b border-line">
                {['#', 'Hotel', 'Company', 'Stay', 'Guest', 'Total', 'Status', ''].map((h) => (
                  <th key={h} className="px-5 py-3 font-semibold tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {list.data.data.map((b) => (
                <tr key={b.id} className="border-b border-line last:border-0">
                  <td className="px-5 py-3.5 text-ink-3">
                    {b.id}
                    <span className="block text-xs">{formatDate(b.created_at.slice(0, 10))}</span>
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="font-medium">{b.hotel_name}</span>
                    <span className="block text-xs text-ink-3">{b.city_name}</span>
                  </td>
                  <td className="px-5 py-3.5">
                    <Link to={`/companies/${b.company_id}`} className="hover:text-terracotta">
                      {b.company_name}
                    </Link>
                  </td>
                  <td className="px-5 py-3.5">
                    {formatDateRange(b.check_in, b.check_out)}
                    <span className="block text-xs text-ink-3">
                      {plural(b.nights, 'night')} · {b.room_type} × {b.rooms}
                    </span>
                  </td>
                  <td className="px-5 py-3.5">
                    {b.guest_name}
                    <span className="block text-xs text-ink-3">{b.guest_phone}</span>
                  </td>
                  <td className="px-5 py-3.5 font-medium">{formatEgp(b.total_price)}</td>
                  <td className="px-5 py-3.5">
                    <span className={`rounded-full px-2.5 py-1 text-xs capitalize ${STATUS[b.status]}`}>{b.status}</span>
                    {b.cancelled_by && b.status !== 'expired' && <span className="mt-1 block text-xs text-ink-3">by {b.cancelled_by}</span>}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    {['pending', 'confirmed', 'paid'].includes(b.status) && (
                      <Button variant="ghost" size="sm" onClick={() => setCancelling(b)}>
                        {b.status === 'paid' ? 'Cancel & refund' : 'Cancel'}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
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
      <StaffCancelDialog booking={cancelling} who="admin" onClose={() => setCancelling(null)} />
    </>
  )
}

/** BE-010: money that arrived for a closed booking and couldn't go back automatically. */
function RefundsDue() {
  const due = useRefundsDue()
  const retry = useRetryRefund()
  const toast = useToast()
  if (!due.data || due.data.length === 0) return null
  return (
    <section className="mt-6 rounded-[20px] border border-terracotta/40 bg-terracotta-soft p-5">
      <h2 className="font-bold text-terracotta-strong">{plural(due.data.length, 'payment')} to refund by hand</h2>
      <p className="mt-1 text-sm text-ink-2">
        These travelers paid after their booking closed, and the automatic refund failed. Retry once the payment provider works, or refund in its dashboard.
      </p>
      <ul className="mt-4 space-y-2">
        {due.data.map((r) => (
          <li key={r.payment_id} className="flex flex-wrap items-center gap-3 rounded-xl bg-card px-4 py-3 text-sm">
            <span className="font-medium">{formatEgp(r.amount)}</span>
            <span className="text-ink-2">
              booking #{r.booking_id} ({r.booking_status}) · {r.company_name} · {r.provider}
              {r.paid_at && ` · paid ${formatDate(r.paid_at.slice(0, 10))}`}
            </span>
            <Button
              size="sm"
              className="ml-auto"
              loading={retry.isPending && retry.variables === r.payment_id}
              onClick={() =>
                retry.mutate(r.payment_id, {
                  onSuccess: () => toast('Refunded'),
                  onError: (err) => toast(err.message, 'error'),
                })
              }
            >
              Retry refund
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}

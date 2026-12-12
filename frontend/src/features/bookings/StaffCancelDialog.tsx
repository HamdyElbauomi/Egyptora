import { useState } from 'react'
import { useStaffCancelBooking, type Booking } from '@/api/bookings'
import { Button } from '@/components/ui/Button'
import { Dialog } from '@/components/ui/Dialog'
import { TextField } from '@/components/ui/TextField'
import { useToast } from '@/components/ui/Toast'
import { formatEgp } from '@/lib/format'

/** BL-003: a company or the admin cancels a booking. A paid one is refunded in full; the traveler gets the reason. */
export function StaffCancelDialog({ booking, who, onClose }: { booking: Booking | null; who: 'company' | 'admin'; onClose: () => void }) {
  const cancel = useStaffCancelBooking(who)
  const toast = useToast()
  const [reason, setReason] = useState('')
  const paid = booking?.status === 'paid'
  const close = () => {
    setReason('')
    onClose()
  }
  return (
    <Dialog
      open={booking !== null}
      onClose={close}
      title={paid ? 'Cancel and refund this booking?' : 'Cancel this booking?'}
      description={
        paid
          ? `The traveler gets ${booking ? formatEgp(booking.total_price) : 'the full amount'} back and an email with your reason. This can’t be undone.`
          : 'The traveler gets an email with your reason. Nothing was charged. This can’t be undone.'
      }
      footer={
        <>
          <Button variant="outline" onClick={close}>
            Back
          </Button>
          <Button
            loading={cancel.isPending}
            disabled={reason.trim().length < 5}
            onClick={() =>
              booking &&
              cancel.mutate(
                { id: booking.id, reason: reason.trim() },
                {
                  onSuccess: () => {
                    toast(paid ? 'Cancelled — the traveler is refunded' : 'Cancelled — the traveler has been told')
                    close()
                  },
                  onError: (err) => toast(err.message, 'error'),
                },
              )
            }
          >
            {paid ? 'Cancel and refund' : 'Cancel booking'}
          </Button>
        </>
      }
    >
      <TextField
        label="Reason the traveler will read"
        placeholder="The hotel closed for repairs on these dates"
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        maxLength={500}
      />
    </Dialog>
  )
}

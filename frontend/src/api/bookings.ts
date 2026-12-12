import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap, type Schemas } from './client'

export type Booking = Schemas['BookingOut']
export type BookingIn = Schemas['BookingIn']
export type Payment = Schemas['PaymentOut']
export type BookingStatus = Booking['status']

export function useMyBookings(tripId?: number) {
  return useQuery({
    queryKey: ['bookings', tripId ?? 'all'],
    queryFn: async () => unwrap(await api.GET('/api/v1/bookings', { params: { query: tripId ? { trip_id: tripId } : {} } })),
  })
}

export function useBooking(id: number) {
  return useQuery({
    queryKey: ['booking', id],
    queryFn: async () => unwrap(await api.GET('/api/v1/bookings/{booking_id}', { params: { path: { booking_id: id } } })),
    enabled: Number.isFinite(id),
    // while the company decides, look again now and then so "confirmed" shows up without a reload
    refetchInterval: (q) => (q.state.data?.status === 'pending' ? 30_000 : false),
  })
}

function useBookingUpdate<T>(fn: (input: T) => Promise<Booking>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (booking) => {
      queryClient.setQueryData(['booking', booking.id], booking)
      void queryClient.invalidateQueries({ queryKey: ['bookings'] })
    },
  })
}

export function useCreateBooking() {
  return useBookingUpdate(async (body: BookingIn) => unwrap(await api.POST('/api/v1/bookings', { body })))
}

export function useCancelBooking(id: number) {
  return useBookingUpdate(async (body: Schemas['CancelIn']) =>
    unwrap(await api.POST('/api/v1/bookings/{booking_id}/cancel', { params: { path: { booking_id: id } }, body })),
  )
}

/** Starts a payment and returns where to send the traveler (the test card page, or Paymob). */
export function useStartPayment(bookingId: number) {
  return useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/v1/bookings/{booking_id}/pay', { params: { path: { booking_id: bookingId } } })),
  })
}

export function usePayment(id: number) {
  return useQuery({
    queryKey: ['payment', id],
    queryFn: async () => unwrap(await api.GET('/api/v1/payments/{payment_id}', { params: { path: { payment_id: id } } })),
    enabled: Number.isFinite(id),
    // Paymob tells the API by callback; until then the payment is pending
    refetchInterval: (q) => (q.state.data?.status === 'pending' && q.state.data.provider !== 'fake' ? 3_000 : false),
  })
}

export function useFakeComplete(paymentId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (success: boolean) =>
      unwrap(await api.POST('/api/v1/payments/{payment_id}/fake-complete', { params: { path: { payment_id: paymentId } }, body: { success } })),
    onSuccess: (payment) => {
      queryClient.setQueryData(['payment', payment.id], payment)
      void queryClient.invalidateQueries({ queryKey: ['booking', payment.booking_id] })
      void queryClient.invalidateQueries({ queryKey: ['bookings'] })
    },
  })
}

/* ------------------------------------------------------------------ company */

export function useCompanyBookings(status: BookingStatus | undefined, page: number) {
  return useQuery({
    queryKey: ['company-bookings', status ?? 'all', page],
    queryFn: async () => unwrap(await api.GET('/api/v1/company/bookings', { params: { query: { status, page, limit: 20 } } })),
  })
}

export function useDecideBooking() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, decision, reason }: { id: number; decision: 'confirm' | 'reject'; reason?: string }) =>
      decision === 'confirm'
        ? unwrap(await api.POST('/api/v1/company/bookings/{booking_id}/confirm', { params: { path: { booking_id: id } } }))
        : unwrap(await api.POST('/api/v1/company/bookings/{booking_id}/reject', { params: { path: { booking_id: id } }, body: { reason: reason ?? '' } })),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['company-bookings'] })
      void queryClient.invalidateQueries({ queryKey: ['company-dashboard'] })
    },
  })
}

/** BL-003: the company (paid bookings, until the stay ends) or the admin (any open or paid booking) cancels with a
    reason; a paid booking is refunded in full. */
export function useStaffCancelBooking(who: 'company' | 'admin') {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, reason }: { id: number; reason: string }) =>
      who === 'company'
        ? unwrap(await api.POST('/api/v1/company/bookings/{booking_id}/cancel', { params: { path: { booking_id: id } }, body: { reason } }))
        : unwrap(await api.POST('/api/v1/admin/bookings/{booking_id}/cancel', { params: { path: { booking_id: id } }, body: { reason } })),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: [who === 'company' ? 'company-bookings' : 'admin-bookings'] })
      if (who === 'company') void queryClient.invalidateQueries({ queryKey: ['company-dashboard'] })
    },
  })
}

/* ------------------------------------------------------------------ admin */

export function useAdminBookings(status: BookingStatus | undefined, page: number) {
  return useQuery({
    queryKey: ['admin-bookings', status ?? 'all', page],
    queryFn: async () => unwrap(await api.GET('/api/v1/admin/bookings', { params: { query: { status, page, limit: 20 } } })),
  })
}

/** BE-010: payments owed back to travelers after an automatic refund failed. */
export function useRefundsDue() {
  return useQuery({
    queryKey: ['admin-refunds-due'],
    queryFn: async () => unwrap(await api.GET('/api/v1/admin/payments/refunds-due')),
  })
}

export function useRetryRefund() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (paymentId: number) =>
      unwrap(await api.POST('/api/v1/admin/payments/{payment_id}/refund', { params: { path: { payment_id: paymentId } } })),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-refunds-due'] })
      void queryClient.invalidateQueries({ queryKey: ['admin-stats'] })
    },
  })
}

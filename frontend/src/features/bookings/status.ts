import type { BookingStatus } from '@/api/bookings'

export const STATUS: Record<BookingStatus, { label: string; cls: string; text: string }> = {
  pending: { label: 'Waiting for the company', cls: 'bg-gold-soft text-ink', text: 'The company is checking the room. You’ll get an email when they answer.' },
  confirmed: { label: 'Confirmed · pay now', cls: 'bg-terracotta-soft text-terracotta-strong', text: 'The room is yours once you pay.' },
  paid: { label: 'Paid', cls: 'bg-nile-soft text-nile-strong', text: 'You’re booked. Show the confirmation email at check-in.' },
  rejected: { label: 'Not available', cls: 'bg-muted text-ink-2', text: 'The company couldn’t take this booking.' },
  cancelled: { label: 'Cancelled', cls: 'bg-muted text-ink-3', text: 'This booking was cancelled.' },
  expired: { label: 'Expired', cls: 'bg-muted text-ink-3', text: 'This booking ran out of time. Nothing was charged.' },
}

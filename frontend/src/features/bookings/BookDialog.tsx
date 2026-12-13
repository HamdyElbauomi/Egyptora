import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCreateBooking } from '@/api/bookings'
import type { HotelOffer, Trip } from '@/api/queries'
import { useAuth } from '@/auth/AuthProvider'
import { Button, ButtonLink } from '@/components/ui/Button'
import { Dialog } from '@/components/ui/Dialog'
import { Icon } from '@/components/ui/Icon'
import { TextField } from '@/components/ui/TextField'
import { useToast } from '@/components/ui/Toast'
import { formatEgp, plural } from '@/lib/format'

function today(): string {
  const d = new Date()
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}

/** The trip's nights in this hotel's city, as a ready check-in date and length. */
function tripStay(trip: Trip | undefined, cityId: number): { checkIn: string; nights: number } | null {
  const nights = trip?.itinerary.filter((d) => d.city_id === cityId && d.date) ?? []
  if (!nights.length || !nights[0].date) return null
  return { checkIn: nights[0].date, nights: nights.length }
}

/** Ask the company for this offer's room. The company confirms, then the traveler pays. */
export function BookDialog({
  hotel,
  offer,
  trip,
  onClose,
}: {
  hotel: { id: number; name: string; city_id: number }
  offer: HotelOffer | null
  trip?: Trip
  onClose: () => void
}) {
  return (
    <Dialog
      open={offer !== null}
      onClose={onClose}
      title={`Book ${hotel.name}`}
      description={offer ? `${offer.room_type} · from ${offer.company.name}` : undefined}
    >
      {offer && <BookForm key={offer.offer_id} hotel={hotel} offer={offer} trip={trip} onClose={onClose} />}
    </Dialog>
  )
}

function BookForm({
  hotel,
  offer,
  trip,
  onClose,
}: {
  hotel: { id: number; name: string; city_id: number }
  offer: HotelOffer
  trip?: Trip
  onClose: () => void
}) {
  const { session, user } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const create = useCreateBooking()
  const stay = tripStay(trip, hotel.city_id)
  const [form, setForm] = useState({
    checkIn: stay && stay.checkIn >= today() ? stay.checkIn : '',
    nights: stay?.nights ?? 2,
    rooms: trip?.rooms ?? 1, // BL-004: one room per two travelers, as the trip's cost assumes
    guests: Math.max(1, trip?.travelers ?? 2),
    name: user?.name ?? '',
    phone: '',
    note: '',
    accepted: false,
  })
  const total = offer.price_per_night * form.nights * form.rooms

  if (session?.role !== 'traveler')
    return (
      <div className="text-center">
        <p className="text-ink-2">{session ? 'Bookings are made from a traveler account.' : 'Sign in to book. It takes a minute.'}</p>
        {!session && (
          <ButtonLink to={`/sign-in?next=${encodeURIComponent(window.location.pathname)}`} className="mt-5">
            Sign in to book
          </ButtonLink>
        )}
      </div>
    )

  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate(
      {
        offer_id: offer.offer_id,
        check_in: form.checkIn,
        nights: form.nights,
        rooms: form.rooms,
        guests: form.guests,
        guest_name: form.name.trim(),
        guest_phone: form.phone.trim(),
        note: form.note.trim() || null,
        trip_id: trip?.id ?? null,
        accept_terms: true,
      },
      {
        onSuccess: (b) => {
          toast(`Request sent to ${offer.company.name}`)
          onClose()
          navigate(`/bookings/${b.id}`)
        },
        onError: (err) => toast(err.message, 'error'),
      },
    )
  }

  const num = (key: 'nights' | 'rooms' | 'guests', min: number, max: number) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [key]: Math.min(max, Math.max(min, Number(e.target.value) || min)) }))

  return (
    <form onSubmit={submit} className="space-y-4">
      {stay && <p className="rounded-xl bg-nile-soft px-4 py-3 text-sm text-nile-strong">Dates filled in from your trip’s nights in this city.</p>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <TextField
          className="col-span-2"
          label="Check-in"
          type="date"
          min={today()}
          required
          value={form.checkIn}
          onChange={(e) => setForm((f) => ({ ...f, checkIn: e.target.value }))}
        />
        <TextField label="Nights" type="number" min={1} max={30} required value={form.nights} onChange={num('nights', 1, 30)} />
        <TextField label="Rooms" type="number" min={1} max={10} required value={form.rooms} onChange={num('rooms', 1, 10)} />
      </div>
      <div className="grid gap-3 sm:grid-cols-[1fr_1fr_100px]">
        <TextField
          label="Guest name"
          icon="user"
          required
          minLength={2}
          autoComplete="name"
          value={form.name}
          onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
        />
        <TextField
          label="Phone"
          icon="chat"
          type="tel"
          required
          minLength={6}
          autoComplete="tel"
          placeholder="+20 …"
          value={form.phone}
          onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))}
        />
        <TextField label="Guests" type="number" min={1} max={40} value={form.guests} onChange={num('guests', 1, 40)} />
      </div>
      <TextField
        label="Note for the company (optional)"
        placeholder="Late arrival, a quiet room…"
        value={form.note}
        onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))}
      />

      <div className="rounded-2xl bg-muted p-4 text-sm">
        <div className="flex justify-between">
          <span className="text-ink-2">
            {formatEgp(offer.price_per_night)} × {plural(form.nights, 'night')} × {plural(form.rooms, 'room')}
          </span>
          <span className="font-display text-xl">{formatEgp(total)}</span>
        </div>
        <p className="mt-2 flex gap-2 text-ink-2">
          <Icon name={offer.free_cancellation ? 'check' : 'alert'} size={16} className="mt-0.5 shrink-0" />
          {offer.free_cancellation
            ? `Free cancellation up to ${plural(offer.cancellation_days || 1, 'day')} before check-in.`
            : 'This offer can’t be refunded once paid.'}
        </p>
        <p className="mt-1 flex gap-2 text-ink-2">
          <Icon name="clock" size={16} className="mt-0.5 shrink-0" />
          Nothing is charged now. {offer.company.name} confirms the room, then you pay.
        </p>
      </div>

      <label className="flex items-start gap-3 text-sm text-ink-2">
        <input
          type="checkbox"
          className="mt-0.5 size-4 accent-[#b5552e]"
          checked={form.accepted}
          onChange={(e) => setForm((f) => ({ ...f, accepted: e.target.checked }))}
        />
        <span>
          I accept the{' '}
          <Link to="/refunds" target="_blank" className="font-semibold text-terracotta-strong hover:underline">
            booking and refund policy
          </Link>
          .
        </span>
      </label>

      <div className="flex justify-end gap-3 pt-1">
        <Button variant="outline" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" icon="arrowR" loading={create.isPending} disabled={!form.checkIn || !form.accepted}>
          Send request
        </Button>
      </div>
    </form>
  )
}

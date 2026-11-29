import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { useFakeComplete, usePayment } from '@/api/bookings'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { PageLoader, Spinner } from '@/components/ui/Spinner'
import { formatEgp } from '@/lib/format'

/** Where travelers land to pay: the test card page for test payments, and the "how did it go" page after Paymob. */
export function PayPage() {
  const id = Number(useParams().paymentId)
  const payment = usePayment(id)
  const complete = useFakeComplete(id)

  return (
    <div className="flex min-h-dvh flex-col bg-canvas px-4 py-6 sm:px-12">
      <Logo size="sm" to="/trips" />
      <main className="flex flex-1 items-center justify-center py-10">
        <div className="w-full max-w-[440px]">
          {payment.isPending ? (
            <PageLoader />
          ) : payment.isError ? (
            <ErrorState
              title={payment.error instanceof ApiError && payment.error.status === 404 ? 'Payment not found' : 'We couldn’t load this payment'}
              action={<ButtonLink to="/bookings">My bookings</ButtonLink>}
            />
          ) : payment.data.status === 'succeeded' ? (
            <Result icon="check" tone="bg-nile text-white" title="Paid — you’re booked" bookingId={payment.data.booking_id}>
              {formatEgp(payment.data.amount)} paid. The company has been told, and the confirmation is in your email.
            </Result>
          ) : payment.data.status === 'failed' ? (
            <Result icon="alert" tone="bg-terracotta-soft text-terracotta" title="The payment didn’t go through" bookingId={payment.data.booking_id} retry>
              {payment.data.failure_reason ?? 'Your card wasn’t charged.'} You can try again from the booking.
            </Result>
          ) : payment.data.status === 'refunded' ? (
            <Result icon="flip" tone="bg-muted text-ink" title="Refunded" bookingId={payment.data.booking_id}>
              This payment was refunded.
            </Result>
          ) : payment.data.provider === 'fake' ? (
            <TestCard amount={payment.data.amount} busy={complete.isPending} error={complete.error?.message} onPay={(ok) => complete.mutate(ok)} />
          ) : (
            <div className="text-center">
              <Spinner size={32} />
              <p className="mt-4 font-display text-2xl">Checking your payment…</p>
              <p className="mt-2 text-ink-2">This takes a few seconds after you finish on the payment page.</p>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}

function Result({
  icon,
  tone,
  title,
  bookingId,
  retry,
  children,
}: {
  icon: 'check' | 'alert' | 'flip'
  tone: string
  title: string
  bookingId: number
  retry?: boolean
  children: React.ReactNode
}) {
  return (
    <div className="rounded-[24px] border border-line bg-card p-8 text-center shadow-card">
      <span className={`mx-auto grid size-16 place-items-center rounded-full ${tone}`}>
        <Icon name={icon} size={28} />
      </span>
      <h1 className="mt-5 font-display text-[32px] leading-tight">{title}</h1>
      <p className="mt-3 text-ink-2">{children}</p>
      <ButtonLink to={`/bookings/${bookingId}`} icon="arrowR" className="mt-6">
        {retry ? 'Back to the booking' : 'See the booking'}
      </ButtonLink>
    </div>
  )
}

/** The fake provider's card form. Any number works; "Decline" tries the failed-payment path. No money moves. */
function TestCard({ amount, busy, error, onPay }: { amount: number; busy: boolean; error?: string; onPay: (success: boolean) => void }) {
  const [card, setCard] = useState('4242 4242 4242 4242')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onPay(true)
  }
  return (
    <form onSubmit={submit} className="rounded-[24px] border border-line bg-card p-8 shadow-card">
      <p className="flex items-center gap-2 rounded-xl bg-gold-soft px-3.5 py-2.5 text-xs">
        <Icon name="alert" size={15} /> Test payment — no real money moves.
      </p>
      <p className="mt-6 text-sm text-ink-2">Amount</p>
      <p className="font-display text-[40px] leading-none">{formatEgp(amount)}</p>
      <label className="mt-6 block text-sm font-medium">
        Card number
        <input
          value={card}
          onChange={(e) => setCard(e.target.value)}
          inputMode="numeric"
          className="mt-2 h-[52px] w-full rounded-xl border border-line-strong bg-canvas px-4 font-mono tracking-wider outline-none focus:border-terracotta"
        />
      </label>
      <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
        <input defaultValue="12 / 30" aria-label="Expiry" className="h-[52px] rounded-xl border border-line-strong bg-canvas px-4 outline-none" />
        <input defaultValue="123" aria-label="CVC" className="h-[52px] rounded-xl border border-line-strong bg-canvas px-4 outline-none" />
      </div>
      {error && <p className="mt-4 text-sm text-terracotta-strong">{error}</p>}
      <Button type="submit" size="lg" variant="accent" loading={busy} className="mt-6 w-full">
        Pay {formatEgp(amount)}
      </Button>
      <button type="button" disabled={busy} onClick={() => onPay(false)} className="mt-3 w-full text-center text-sm text-ink-3 hover:text-ink">
        Try a declined card
      </button>
    </form>
  )
}

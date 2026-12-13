import { useRef, useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { useAddItem, type Trip } from '@/api/queries'
import { useAskPlace, usePlace, type Answer, type PlaceDetail } from '@/api/scans'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { formatEgp, formatTime } from '@/lib/format'
import { placePhoto } from '@/lib/photos'
import { formatDuration } from '../trips/tripMath'
import { useOptionalTrip } from '../trips/TripLayout'
import { AiNote } from '@/components/ui/AiNote'

const QUICK_QUESTIONS = ['Who built it?', 'Why is it famous?', 'When is it open?']

/** T12 · A place: verified facts and story, add it to the trip, and questions answered only from verified notes. */
export function PlacePage() {
  const trip = useOptionalTrip()
  const place = usePlace(Number(useParams().placeId))
  const confidence = (useLocation().state as { confidence?: number } | null)?.confidence
  const askInput = useRef<HTMLInputElement>(null)

  if (place.isPending) return <PageLoader />
  if (place.isError) return <ErrorState title="We couldn’t load this place" action={<Button onClick={() => place.refetch()}>Try again</Button>} />
  const p = place.data
  const photo = placePhoto(p.name, p.city_name, p.image_url ?? p.images[0]?.image_url)
  const facts = [
    { label: 'Era', value: p.era },
    { label: 'Open', value: p.opening_hours },
    { label: 'Ticket', value: p.ticket_price === null ? null : p.ticket_price ? formatEgp(p.ticket_price) : 'Free' },
    { label: 'Plan for', value: p.visit_minutes ? formatDuration(p.visit_minutes) : null },
  ].filter((f): f is { label: string; value: string } => Boolean(f.value))

  return (
    <div className="mx-auto grid max-w-[1440px] gap-10 px-4 py-8 sm:px-12 lg:grid-cols-[minmax(0,1fr)_440px] lg:px-16 lg:py-12">
      <div className="min-w-0">
        <div className="grid items-end gap-8 md:grid-cols-[300px_minmax(0,1fr)]">
          <img src={photo} alt={p.name} className="arch h-[380px] w-full object-cover" />
          <div>
            <div className="flex flex-wrap gap-2 text-xs">
              {confidence !== undefined && <span className="rounded-full bg-muted px-2.5 py-1">{Math.round(confidence * 100)}% match</span>}
              {p.verified_info && <span className="rounded-full bg-muted px-2.5 py-1">Verified info</span>}
            </div>
            <p className="eyebrow mt-5 flex items-center gap-3 text-terracotta">
              <span className="h-px w-8 bg-terracotta" />
              {p.city_name} · {p.type}
            </p>
            <h1 className={`mt-3 font-display leading-[1.02] ${p.name.length > 16 ? 'text-[44px] sm:text-[60px]' : 'text-[52px] sm:text-[80px]'}`}>{p.name}</h1>
            {p.short_description && <p className="mt-4 text-[17px] text-ink-2">{p.short_description}</p>}
            <div className="mt-6 flex flex-wrap gap-3">
              {trip ? (
                <AddToTrip place={p} trip={trip} />
              ) : (
                <ButtonLink to="/trips" icon="plus">
                  Add to a trip
                </ButtonLink>
              )}
              {p.verified_info && (
                <Button variant="outline" icon="chat" onClick={() => askInput.current?.focus()}>
                  Ask about it
                </Button>
              )}
            </div>
          </div>
        </div>

        {facts.length > 0 && (
          <dl className="mt-10 grid grid-cols-2 gap-6 border-t border-line pt-6 sm:grid-cols-4">
            {facts.map((f) => (
              <div key={f.label}>
                <dt className="eyebrow text-ink-3">{f.label}</dt>
                <dd className="mt-2 font-display text-2xl">{f.value}</dd>
              </div>
            ))}
          </dl>
        )}
        {p.verified_info && <p className="mt-6 max-w-[760px] text-[15px] leading-relaxed whitespace-pre-line text-ink-2">{p.verified_info}</p>}
        <p className="mt-5 flex items-center gap-2 text-xs text-ink-3">
          <Icon name="shield" size={15} />
          Source: verified place information · reviewed by the Egyptora team
          {p.source_url && (
            <a href={p.source_url} target="_blank" rel="noreferrer" className="text-terracotta hover:underline">
              {new URL(p.source_url).hostname.replace(/^www\./, '')}
            </a>
          )}
        </p>
      </div>

      {p.verified_info ? <Ask place={p} input={askInput} /> : null}
    </div>
  )
}

function AddToTrip({ place, trip }: { place: PlaceDetail; trip: Trip }) {
  const add = useAddItem(trip.id)
  const toast = useToast()
  const where = trip.itinerary.flatMap((d) => d.items.filter((i) => i.place_id === place.id).map((i) => ({ day: d, item: i })))[0]
  const day = trip.itinerary.find((d) => d.city_id === place.city_id)

  if (where)
    return (
      <ButtonLink to={`/trips/${trip.id}?day=${where.day.day_number}`} variant="outline" leadingIcon="check">
        In your trip · Day {where.day.day_number}
        {where.item.start_time ? `, ${formatTime(where.item.start_time)}` : ''}
      </ButtonLink>
    )
  if (!day) return <p className="self-center text-sm text-ink-3">Not in one of your trip’s cities.</p>
  return (
    <Button
      icon="plus"
      loading={add.isPending}
      onClick={() =>
        add.mutate(
          { dayId: day.id, body: { place_id: place.id, type: 'visit' } },
          { onSuccess: () => toast(`${place.name} added to day ${day.day_number}`), onError: (err) => toast(err.message, 'error') },
        )
      }
    >
      Add to your trip
    </Button>
  )
}

function Ask({ place, input }: { place: PlaceDetail; input: React.RefObject<HTMLInputElement | null> }) {
  const ask = useAskPlace(place.id)
  const toast = useToast()
  const [question, setQuestion] = useState('')
  const [answers, setAnswers] = useState<{ q: string; a: Answer }[]>([])

  const send = (q: string) => {
    const text = q.trim()
    if (!text || ask.isPending) return
    setQuestion('')
    ask.mutate(text, {
      onSuccess: (a) => setAnswers((list) => [...list, { q: text, a }]),
      onError: (err) => toast(err.message, 'error'),
    })
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    send(question)
  }

  return (
    <section
      aria-label="Ask about this place"
      className="flex min-h-[520px] flex-col rounded-[24px] border border-line bg-card p-6 lg:sticky lg:top-24 lg:max-h-[calc(100dvh-120px)]"
    >
      <p className="flex items-center gap-2.5 font-medium">
        <Icon name="chat" size={18} className="text-terracotta" /> Ask about this place
      </p>
      <ol className="mt-5 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto">
        {answers.length === 0 && !ask.isPending && (
          <li className="flex flex-wrap gap-2">
            {QUICK_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => send(q)}
                className="rounded-full border border-line-strong px-3.5 py-2 text-sm hover:border-line-muted"
              >
                {q}
              </button>
            ))}
          </li>
        )}
        {answers.map(({ q, a }, i) => (
          <li key={i} className="space-y-3">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-inverse px-4 py-2.5 text-sm text-on-dark">{q}</p>
            <div className="w-fit max-w-[90%] rounded-2xl rounded-bl-md bg-muted px-4 py-3 text-sm">
              <p className={a.grounded ? '' : 'text-ink-2'}>{a.answer}</p>
              {a.grounded && (
                <p className="mt-2 flex items-center gap-1.5 text-xs text-ink-3">
                  <Icon name="shield" size={13} /> From verified info
                </p>
              )}
            </div>
          </li>
        ))}
        {ask.isPending && <li className="w-fit rounded-2xl bg-muted px-4 py-3 text-sm text-ink-3">Looking in the verified notes…</li>}
      </ol>
      <form
        onSubmit={submit}
        className="mt-4 flex items-center gap-2 rounded-full border border-line-strong bg-canvas p-1.5 pl-4 focus-within:border-terracotta"
      >
        <label htmlFor="ask-input" className="sr-only">
          Your question
        </label>
        <input
          id="ask-input"
          ref={input}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={300}
          placeholder="Ask a question… Arabic works too"
          className="min-w-0 flex-1 bg-transparent py-1.5 text-sm outline-none placeholder:text-ink-4"
        />
        <button
          type="submit"
          aria-label="Ask"
          disabled={!question.trim() || ask.isPending}
          className="grid size-9 shrink-0 place-items-center rounded-full bg-terracotta text-white disabled:opacity-40"
        >
          <Icon name="send" size={16} />
        </button>
      </form>
      <AiNote what="Your question" className="mt-2 px-2" />
      <Link to="/scan" className="mt-3 text-center text-xs text-ink-3 hover:text-ink">
        Scan another monument
      </Link>
    </section>
  )
}

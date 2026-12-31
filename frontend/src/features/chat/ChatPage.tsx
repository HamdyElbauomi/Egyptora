import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useDecideChange, useMessages, useSendMessage, type ChatMessage, type Trip, type TripChange } from '@/api/queries'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { useToast } from '@/components/ui/Toast'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { formatEgp, formatNumber, formatTime, plural } from '@/lib/format'
import { placePhoto } from '@/lib/photos'
import { itemDuration, itemTitle, stopCount, TYPE_ICON } from '../trips/tripMath'
import { useCurrentTrip } from '../trips/TripLayout'
import { AiNote } from '@/components/ui/AiNote'

/** Change the trip by asking. Each proposed change waits for Keep or Undo. */
export function ChatPage() {
  const trip = useCurrentTrip()
  const messages = useMessages(trip.id)
  const send = useSendMessage(trip.id)
  const toast = useToast()
  const [text, setText] = useState('')
  const [pending, setPending] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  const location = useLocation()
  const navigate = useNavigate()
  const draft = (location.state as { draft?: string } | null)?.draft
  const list = useMemo(() => messages.data ?? [], [messages.data])
  const latest = [...list].reverse().find((m) => m.change)?.change ?? null

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [list.length, pending])

  const ask = (content: string) => {
    const message = content.trim()
    if (!message || send.isPending) return
    setPending(message)
    setText('')
    send.mutate(message, {
      onError: (err) => {
        toast(err.message, 'error')
        setText(message)
      },
      onSettled: () => setPending(null),
    })
  }

  // a message typed in the trip page's "change anything by asking" box is sent once on arrival
  const sentDraft = useRef(false)
  useEffect(() => {
    if (!draft || sentDraft.current || !messages.isSuccess) return
    sentDraft.current = true
    navigate('.', { replace: true, state: null })
    ask(draft)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft, messages.isSuccess])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    ask(text)
  }

  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      ask(text)
    }
  }

  return (
    <div className="grid lg:min-h-[calc(100dvh-220px)] lg:grid-cols-[minmax(0,1fr)_400px]">
      <section aria-label="Chat" className="flex min-w-0 flex-col px-4 pt-8 sm:px-12 lg:px-16">
        <div className="mx-auto flex w-full max-w-[640px] flex-1 flex-col">
          <MobileTotal trip={trip} change={latest} />
          <div className="flex-1">
            {messages.isPending ? (
              <PageLoader label="Loading the conversation…" />
            ) : messages.isError ? (
              <ErrorState title="We couldn’t load the chat" action={<Button onClick={() => messages.refetch()}>Try again</Button>} />
            ) : (
              <ol className="flex flex-col gap-5 pb-6">
                <li>
                  <Welcome title={trip.title} />
                </li>
                {list.map((m) => (
                  <li key={m.id}>{m.role === 'user' ? <UserBubble text={m.content} /> : <AssistantMessage tripId={trip.id} message={m} />}</li>
                ))}
                {pending && (
                  <>
                    <li>
                      <UserBubble text={pending} />
                    </li>
                    <li className="flex items-end gap-3">
                      <Avatar />
                      <p className="flex items-center gap-2.5 rounded-2xl rounded-bl-md bg-muted px-4 py-3 text-[15px] text-ink-2">
                        <span className="flex gap-1" aria-hidden>
                          <span className="size-1.5 animate-bounce rounded-full bg-terracotta" />
                          <span className="size-1.5 animate-bounce rounded-full bg-sand [animation-delay:120ms]" />
                          <span className="size-1.5 animate-bounce rounded-full bg-nile [animation-delay:240ms]" />
                        </span>
                        Working on your trip…
                      </p>
                    </li>
                  </>
                )}
              </ol>
            )}
            <div ref={end} />
          </div>

          <div className="sticky bottom-0 -mx-4 bg-canvas/95 px-4 pt-3 pb-6 backdrop-blur sm:mx-0 sm:px-0">
            <div className="mb-3 flex gap-2 overflow-x-auto pb-1">
              {suggestions(trip).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => ask(s)}
                  disabled={send.isPending}
                  className="flex shrink-0 items-center gap-2 rounded-full border border-line-strong bg-card px-4 py-2 text-sm font-medium hover:border-line-muted disabled:opacity-50"
                >
                  <Icon name="spark" size={14} />
                  {s}
                </button>
              ))}
            </div>
            <form onSubmit={submit} className="flex items-end gap-2 rounded-[28px] border border-line bg-card p-2 pl-5 shadow-card">
              <label htmlFor="chat-input" className="sr-only">
                Ask for any change
              </label>
              <textarea
                id="chat-input"
                rows={1}
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={onKey}
                maxLength={1000}
                placeholder="Ask for any change… Arabic works too"
                className="max-h-40 min-h-11 flex-1 resize-none bg-transparent py-2.5 text-[15px] outline-none placeholder:text-ink-4"
              />
              <button
                type="submit"
                aria-label="Send"
                disabled={!text.trim() || send.isPending}
                className="grid size-11 shrink-0 place-items-center rounded-full bg-terracotta text-white hover:bg-terracotta-strong disabled:opacity-40"
              >
                <Icon name="send" size={18} />
              </button>
            </form>
            <AiNote what="Your message and this trip’s plan" className="mt-2 px-3" />
          </div>
        </div>
      </section>

      <LivePanel trip={trip} change={latest} />
    </div>
  )
}

/** Quick asks the rule-based agent understands, filled in with this trip's own days and cities. */
function suggestions(trip: Trip): string[] {
  const busiest = [...trip.itinerary].sort((a, b) => stopCount(b) - stopCount(a))[0]
  const firstCity = trip.itinerary[0]?.city_name
  const lastCity = trip.itinerary[trip.itinerary.length - 1]?.city_name
  return [
    busiest ? `Make day ${busiest.day_number} lighter` : null,
    firstCity ? `Cheaper hotel in ${firstCity}` : null,
    lastCity ? `Better hotel in ${lastCity}` : null,
  ].filter((s): s is string => Boolean(s))
}

function Avatar() {
  return (
    <span className="grid size-7 shrink-0 place-items-center rounded-full bg-terracotta text-on-dark" aria-hidden>
      <Icon name="spark" size={14} />
    </span>
  )
}

function UserBubble({ text }: { text: string }) {
  return (
    <p className="ml-auto w-fit max-w-[85%] rounded-[20px] rounded-br-md bg-inverse px-4 py-3 text-[15px] whitespace-pre-wrap text-on-dark">{text}</p>
  )
}

function AssistantMessage({ tripId, message }: { tripId: number; message: ChatMessage }) {
  if (message.change) return <ChangeCard tripId={tripId} change={message.change} text={message.content} />
  return (
    <div className="flex items-end gap-3">
      <Avatar />
      <p className="max-w-[85%] rounded-[20px] rounded-bl-md bg-muted px-4 py-3 text-[15px] leading-relaxed whitespace-pre-wrap">{message.content}</p>
    </div>
  )
}

function Delta({ amount }: { amount: number }) {
  if (amount === 0) return <span className="ml-1 text-base font-medium text-ink-3">±0</span>
  return (
    <span className={`ml-1 text-base font-medium tabular-nums ${amount < 0 ? 'text-nile' : 'text-terracotta'}`}>
      {amount < 0 ? '−' : '+'} EGP {formatNumber(Math.abs(amount))}
    </span>
  )
}

const STATUS: Record<string, { label: string; cls: string }> = {
  proposed: { label: 'Suggested', cls: 'bg-gold-soft text-ink' },
  kept: { label: 'Updated', cls: 'bg-nile-soft text-nile-strong' },
  undone: { label: 'Undone', cls: 'bg-muted text-ink-3' },
}

function ChangeCard({ tripId, change, text }: { tripId: number; change: TripChange; text: string }) {
  const decide = useDecideChange(tripId)
  const toast = useToast()
  const act = (decision: 'keep' | 'undo') =>
    decide.mutate(
      { changeId: change.id, decision },
      {
        onSuccess: ({ change: c }) => toast(c.status === 'kept' ? 'Change kept' : 'Change undone'),
        onError: (err) => toast(err.message, 'error'),
      },
    )
  const days = change.day_numbers.length ? `Day ${change.day_numbers.join(' & Day ')}` : null
  const status = STATUS[change.status] ?? STATUS.proposed

  return (
    <div className="flex items-end gap-3">
      <Avatar />
      <div className={`max-w-[460px] flex-1 rounded-[20px] border border-line bg-card p-5 shadow-card ${change.status === 'undone' ? 'opacity-60' : ''}`}>
        <div className="flex items-center gap-2 text-xs">
          <span className={`rounded-full px-2.5 py-1 font-medium ${status.cls}`}>{status.label}</span>
          {days && <span className="text-ink-3">{days}</span>}
        </div>
        <p className="mt-3 text-[15px] leading-relaxed whitespace-pre-wrap">{text}</p>
        <div className="mt-4 rounded-xl bg-muted px-4 py-3 text-sm">
          <p className={`flex items-start gap-2.5 font-medium ${change.status === 'undone' ? 'line-through' : ''}`}>
            <Icon name="edit" size={16} className="mt-0.5 shrink-0 text-ink-3" />
            {change.summary}
          </p>
          {change.explanation && <p className="mt-1.5 pl-[26px] text-ink-2">{change.explanation}</p>}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <p className="mr-auto text-sm text-ink-3">
            Per person <Delta amount={change.cost_delta} />
          </p>
          {change.status === 'proposed' && (
            <>
              <Button variant="outline" size="sm" onClick={() => act('undo')} disabled={decide.isPending}>
                Undo
              </Button>
              <Button size="sm" icon="check" onClick={() => act('keep')} loading={decide.isPending}>
                Keep it
              </Button>
            </>
          )}
          {change.status === 'kept' && (
            <Button variant="ghost" size="sm" onClick={() => act('undo')} disabled={decide.isPending}>
              Undo
            </Button>
          )}
          {change.status === 'undone' && <span className="text-sm text-ink-3">Your trip is as it was.</span>}
        </div>
      </div>
    </div>
  )
}

function Welcome({ title }: { title: string }) {
  return (
    <div className="flex items-end gap-3">
      <Avatar />
      <p className="max-w-[85%] rounded-[20px] rounded-bl-md bg-muted px-4 py-3 text-[15px] leading-relaxed">
        Your {title} trip is ready. Ask me to change anything — days, places, hotels or budget — or ask about a place. I’ll show what changes and
        what it costs before anything is kept.
      </p>
    </div>
  )
}

const dayDate = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'long', timeZone: 'UTC' })

/** The day the latest change touched (or day 1), its stops and hotel, and the running total. */
function LivePanel({ trip, change }: { trip: Trip; change: TripChange | null }) {
  const pending = change?.status === 'proposed' ? change : null
  const focus = change && change.status !== 'undone' ? change.day_numbers[0] : undefined
  const day = trip.itinerary.find((d) => d.day_number === focus) ?? trip.itinerary[0]

  return (
    <aside className="hidden border-l border-line bg-card lg:block">
      <div className="sticky top-[73px] flex h-[calc(100dvh-73px)] flex-col p-7">
        <Eyebrow>Your trip, live</Eyebrow>
        {day && (
          <div className="mt-5 min-h-0 flex-1 overflow-y-auto">
            <h2 className="font-display text-[26px] leading-tight">
              Day {day.day_number}
              {day.date && ` · ${dayDate.format(new Date(`${day.date}T00:00:00Z`))}`}
            </h2>
            <p className="mt-2 flex items-center gap-2 text-sm text-ink-2">
              {day.city_name} · {plural(stopCount(day), 'stop')}
              {focus === day.day_number && (
                <span className={`rounded-full px-2 py-0.5 text-xs ${pending ? 'bg-gold-soft text-ink' : 'bg-nile-soft text-nile-strong'}`}>
                  {pending ? 'Changing' : 'Changed'}
                </span>
              )}
            </p>
            <ol className="mt-4 space-y-2.5">
              {day.items.map((item) => (
                <li key={item.id} className="flex items-center gap-3.5 rounded-2xl border border-line p-2.5">
                  {item.place_name ? (
                    <img src={placePhoto(item.place_name, day.city_name, item.place_image_url)} alt="" className="size-12 shrink-0 rounded-lg object-cover" />
                  ) : (
                    <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-muted text-ink-3">
                      <Icon name={TYPE_ICON[item.type] ?? 'pin'} size={20} />
                    </span>
                  )}
                  <span className="min-w-0">
                    <span className="block text-xs text-ink-3">{[formatTime(item.start_time), itemDuration(item)].filter(Boolean).join(' · ')}</span>
                    <span className="block truncate font-medium">{itemTitle(item)}</span>
                  </span>
                </li>
              ))}
              {day.hotel && (
                <li className="flex items-center gap-3.5 rounded-2xl border border-nile p-2.5">
                  <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-nile-soft text-nile-strong">
                    <Icon name="bed" size={20} />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-xs text-ink-3">Tonight</span>
                    <span className="block truncate font-medium">
                      {day.hotel.hotel_name} {day.hotel.stars ? '★'.repeat(day.hotel.stars) : ''}
                    </span>
                  </span>
                </li>
              )}
            </ol>
            <ButtonLink to={`/trips/${trip.id}?day=${day.day_number}`} variant="ghost" size="sm" icon="arrowR" className="mt-4">
              Open the full plan
            </ButtonLink>
          </div>
        )}
        <div className="mt-5 flex items-center justify-between rounded-2xl bg-muted p-5">
          <div>
            <p className="text-xs text-ink-3">Estimated per person</p>
            <p className="mt-1 font-display text-[28px] leading-none">{formatEgp(trip.total_cost + (pending?.cost_delta ?? 0))}</p>
          </div>
          {pending && pending.cost_delta !== 0 && (
            <span className={`rounded-full px-2.5 py-1 text-xs ${pending.cost_delta > 0 ? 'bg-terracotta-soft text-terracotta-strong' : 'bg-nile-soft text-nile-strong'}`}>
              {pending.cost_delta > 0 ? '+' : '−'} EGP {formatNumber(Math.abs(pending.cost_delta))}
            </span>
          )}
        </div>
      </div>
    </aside>
  )
}

function MobileTotal({ trip, change }: { trip: Trip; change: TripChange | null }) {
  const pending = change?.status === 'proposed' ? change : null
  return (
    <div className="mb-5 flex items-center justify-between rounded-2xl border border-line bg-card px-4 py-3 lg:hidden">
      <div>
        <p className="text-[13px] text-ink-3">Per person</p>
        <p className="text-lg font-bold">{formatEgp(trip.total_cost)}</p>
      </div>
      {pending && pending.cost_delta !== 0 && (
        <p className="text-sm text-ink-2">
          Change: <Delta amount={pending.cost_delta} />
        </p>
      )}
    </div>
  )
}

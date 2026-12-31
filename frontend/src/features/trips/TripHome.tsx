import { useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import {
  useDeleteItem,
  useDeleteTrip,
  useRegenerateTrip,
  useReorderDay,
  type TripDay,
  type TripItem,
} from '@/api/queries'
import { Button, ButtonLink } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { Menu } from '@/components/ui/Menu'
import { useToast } from '@/components/ui/Toast'
import { AddStopDialog } from './edit/AddStopDialog'
import { ConfirmDialog } from './edit/ConfirmDialog'
import { HotelDialog } from './edit/HotelDialog'
import { StopDialog } from './edit/StopDialog'
import { TripDetailsDialog } from './edit/TripDetailsDialog'
import { useCurrentTrip } from './TripLayout'
import { itemTitle } from './tripMath'
import { TripView } from './TripView'

/** "My trip": the day-by-day plan, editable by hand. */
export function TripHome() {
  const trip = useCurrentTrip()
  const navigate = useNavigate()
  const toast = useToast()
  const fresh = Boolean((useLocation().state as { fresh?: boolean } | null)?.fresh)
  const [params, setParams] = useSearchParams()
  const dayNumber = Number(params.get('day')) || 1

  const [editing, setEditing] = useState<TripItem | null>(null)
  const [addingTo, setAddingTo] = useState<TripDay | null>(null)
  const [hotelFor, setHotelFor] = useState<TripDay | null>(null)
  const [details, setDetails] = useState(false)
  const [confirm, setConfirm] = useState<'regenerate' | 'delete' | null>(null)

  const remove = useDeleteItem(trip.id)
  const reorder = useReorderDay(trip.id)
  const regenerate = useRegenerateTrip(trip.id)
  const deleteTrip = useDeleteTrip()

  const busy = remove.isPending || reorder.isPending

  const move = (day: TripDay, index: number, by: -1 | 1) => {
    const ids = day.items.map((i) => i.id)
    ;[ids[index], ids[index + by]] = [ids[index + by], ids[index]]
    reorder.mutate({ dayId: day.id, itemIds: ids }, { onError: (err) => toast(err.message, 'error') })
  }

  const removeItem = (item: TripItem) =>
    remove.mutate(item.id, {
      onSuccess: () => toast(`${itemTitle(item)} removed`),
      onError: (err) => toast(err.message, 'error'),
    })

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-12 lg:px-16 lg:py-10">
      {fresh && (
        <p className="mb-6 flex items-center gap-3 rounded-2xl bg-nile-soft px-5 py-3.5 text-[15px] text-nile-strong">
          <Icon name="check" size={18} />
          Your trip is ready. It’s a suggestion — change anything by hand or by asking in chat.
        </p>
      )}
      <TripView
        trip={trip}
        dayNumber={dayNumber}
        onDayChange={(n) => setParams({ day: String(n) }, { replace: true })}
        onAddStop={(day) => setAddingTo(day)}
        stopActions={(item, day, index) => (
          <Menu
            label={`Options for ${itemTitle(item)}`}
            actions={[
              { label: 'Edit time, note or cost', icon: 'edit', onSelect: () => setEditing(item) },
              { label: 'Move earlier', icon: 'arrowL', disabled: index === 0 || busy, onSelect: () => move(day, index, -1) },
              { label: 'Move later', icon: 'arrowR', disabled: index === day.items.length - 1 || busy, onSelect: () => move(day, index, 1) },
              { label: 'Remove', icon: 'x', danger: true, disabled: busy, onSelect: () => removeItem(item) },
            ]}
          />
        )}
        hotelAction={(day) => (
          <div className="flex gap-2">
            <Button size="sm" variant="outline" onClick={() => setHotelFor(day)}>
              {day.hotel ? 'Change hotel' : 'Choose a hotel'}
            </Button>
            {day.hotel && (
              <ButtonLink size="sm" to={`/trips/${trip.id}/hotels/${day.hotel.hotel_id}`}>
                Book
              </ButtonLink>
            )}
          </div>
        )}
        hotelLink={(day) => `/trips/${trip.id}/hotels?day=${day.day_number}`}
        aside={
          <>
            <AskBox tripId={trip.id} />
            <div className="flex flex-wrap gap-x-5 gap-y-2 px-1 text-sm">
              <button type="button" onClick={() => setDetails(true)} className="flex items-center gap-1.5 text-ink-2 hover:text-ink">
                <Icon name="edit" size={16} /> Edit details
              </button>
              <button type="button" onClick={() => setConfirm('regenerate')} className="flex items-center gap-1.5 text-ink-2 hover:text-ink">
                <Icon name="flip" size={16} /> New version
              </button>
              <button type="button" onClick={() => setConfirm('delete')} className="flex items-center gap-1.5 text-danger hover:text-terracotta-strong">
                <Icon name="x" size={16} /> Delete trip
              </button>
            </div>
          </>
        }
      />

      <StopDialog tripId={trip.id} item={editing} onClose={() => setEditing(null)} />
      <AddStopDialog trip={trip} day={addingTo} onClose={() => setAddingTo(null)} />
      <HotelDialog trip={trip} day={hotelFor} onClose={() => setHotelFor(null)} />
      <TripDetailsDialog trip={trip} open={details} onClose={() => setDetails(false)} />
      <ConfirmDialog
        open={confirm === 'regenerate'}
        onClose={() => setConfirm(null)}
        title="Make a new version?"
        confirmLabel="Make a new version"
        busy={regenerate.isPending}
        onConfirm={() =>
          regenerate.mutate(undefined, {
            onSuccess: () => {
              setConfirm(null)
              setParams({}, { replace: true })
              toast('Here’s a new version of your trip')
            },
            onError: (err) => toast(err.message, 'error'),
          })
        }
      >
        We’ll plan the days again with the same interests, cities, days and budget. Changes you made by hand will be replaced.
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm === 'delete'}
        onClose={() => setConfirm(null)}
        title="Delete this trip?"
        confirmLabel="Delete trip"
        busy={deleteTrip.isPending}
        onConfirm={() =>
          deleteTrip.mutate(trip.id, {
            onSuccess: () => {
              toast('Trip deleted')
              navigate('/trips', { replace: true })
            },
            onError: (err) => toast(err.message, 'error'),
          })
        }
      >
        “{trip.title}” and its chat will be removed. This can’t be undone.
      </ConfirmDialog>
    </div>
  )
}

const SUGGESTIONS = ['Make day 3 slower', 'Add a cooking class', 'Find a cheaper hotel tonight']

/** "Change anything by asking": suggestions and a box that open the chat with the message ready to send. */
function AskBox({ tripId }: { tripId: number }) {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const ask = (message: string) => navigate(`/trips/${tripId}/chat`, { state: { draft: message } })
  return (
    <section className="rounded-[20px] bg-inverse p-6 text-on-dark">
      <p className="flex items-center gap-2.5 text-lg font-medium">
        <Icon name="spark" size={18} className="text-gold-light" /> Change anything by asking
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button key={s} type="button" onClick={() => ask(s)} className="rounded-full border border-line-inverse px-3.5 py-2 text-sm text-on-dark-muted hover:border-on-dark-muted hover:text-on-dark">
            “{s}”
          </button>
        ))}
      </div>
      <form
        className="mt-4 flex items-center gap-2 rounded-full bg-card p-1.5 pl-4"
        onSubmit={(e) => {
          e.preventDefault()
          if (text.trim()) ask(text.trim())
        }}
      >
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask for any change…"
          aria-label="Ask for a change"
          className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-4"
        />
        <button type="submit" aria-label="Send" className="grid size-9 shrink-0 place-items-center rounded-full bg-terracotta text-on-dark hover:bg-terracotta-strong">
          <Icon name="send" size={16} />
        </button>
      </form>
    </section>
  )
}

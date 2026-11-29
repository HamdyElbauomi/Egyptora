import { useState, type FormEvent } from 'react'
import { useAdminTemplates, useDeleteTemplate, useSaveTemplate, type ReadyTrip } from '@/api/landing'
import { useCities, useInterests } from '@/api/queries'
import { Button } from '@/components/ui/Button'
import { Dialog } from '@/components/ui/Dialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { Select, TextArea } from '@/components/ui/fields'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { TextField } from '@/components/ui/TextField'
import { useToast } from '@/components/ui/Toast'
import { plural } from '@/lib/format'
import { cityPhoto } from '@/lib/photos'
import { card } from './styles'
import { AdminHeader } from './ui'

/** A7 · The ready-made trips on the landing page: add, edit, reorder, hide. */
export function ReadyTripsPage() {
  const list = useAdminTemplates()
  const save = useSaveTemplate()
  const remove = useDeleteTemplate()
  const toast = useToast()
  const [editing, setEditing] = useState<ReadyTrip | 'new' | null>(null)
  const trips = list.data ?? []

  const move = (i: number, by: -1 | 1) => {
    const a = trips[i]
    const b = trips[i + by]
    if (!a || !b) return
    // swap positions; equal positions get distinct ones first
    const pa = a.position === b.position ? i : a.position
    const pb = a.position === b.position ? i + by : b.position
    save.mutate({ id: a.id, body: { position: pb } })
    save.mutate({ id: b.id, body: { position: pa } }, { onError: (err) => toast(err.message, 'error') })
  }

  return (
    <>
      <AdminHeader
        title="Ready-made trips"
        subtitle="The “Start from a trip” row on the landing page. The first three active ones are shown."
        actions={
          <Button leadingIcon="plus" onClick={() => setEditing('new')}>
            Add a trip
          </Button>
        }
      />
      <div className="mt-7">
        {list.isPending ? (
          <PageLoader />
        ) : list.isError ? (
          <ErrorState title="We couldn’t load the trips" action={<Button onClick={() => list.refetch()}>Try again</Button>} />
        ) : trips.length === 0 ? (
          <p className={`${card} p-10 text-center text-ink-2`}>No ready-made trips yet. The landing page hides the row until you add one.</p>
        ) : (
          <ul className="space-y-3">
            {trips.map((t, i) => (
              <li key={t.id} className={`${card} flex flex-wrap items-center gap-4 p-3 pr-5 ${t.is_active ? '' : 'opacity-60'}`}>
                <img src={t.image_url || cityPhoto(t.cities[1]?.name ?? t.cities[0]?.name)} alt="" className="h-20 w-28 shrink-0 rounded-xl object-cover" />
                <div className="min-w-0 flex-1">
                  <p className="font-medium">
                    {t.title}
                    {!t.is_active && <span className="ml-2 rounded-full bg-muted px-2 py-0.5 text-xs">Hidden</span>}
                    {t.is_active && i < 3 && <span className="ml-2 rounded-full bg-nile-soft px-2 py-0.5 text-xs text-nile-strong">On the landing page</span>}
                  </p>
                  <p className="mt-1 text-sm text-ink-2">
                    {plural(t.days, 'day')} · {t.cities.map((c) => c.name).join(' → ')} · {t.budget_level} budget
                  </p>
                  <p className="mt-0.5 truncate text-xs text-ink-3">{t.summary}</p>
                </div>
                <div className="flex items-center gap-1">
                  <IconButton label="Move up" icon="arrowL" rotate disabled={i === 0} onClick={() => move(i, -1)} />
                  <IconButton label="Move down" icon="arrowR" rotate disabled={i === trips.length - 1} onClick={() => move(i, 1)} />
                  <Button size="sm" variant="outline" onClick={() => save.mutate({ id: t.id, body: { is_active: !t.is_active } })}>
                    {t.is_active ? 'Hide' : 'Show'}
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setEditing(t)}>
                    Edit
                  </Button>
                  <IconButton
                    label="Delete"
                    icon="x"
                    onClick={() =>
                      window.confirm(`Delete “${t.title}”?`) &&
                      remove.mutate(t.id, { onSuccess: () => toast('Trip deleted'), onError: (err) => toast(err.message, 'error') })
                    }
                  />
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      <Dialog open={editing !== null} onClose={() => setEditing(null)} title={editing === 'new' ? 'Add a ready-made trip' : 'Edit ready-made trip'} size="lg">
        {editing !== null && (
          <TripForm
            key={editing === 'new' ? 'new' : editing.id}
            trip={editing === 'new' ? null : editing}
            nextPosition={trips.length}
            onDone={() => setEditing(null)}
          />
        )}
      </Dialog>
    </>
  )
}

function IconButton({
  label,
  icon,
  onClick,
  disabled,
  rotate,
}: {
  label: string
  icon: 'arrowL' | 'arrowR' | 'x'
  onClick: () => void
  disabled?: boolean
  rotate?: boolean
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className="grid size-9 place-items-center rounded-full text-ink-2 hover:bg-muted disabled:opacity-30"
    >
      <Icon name={icon} size={18} className={rotate ? 'rotate-90' : ''} />
    </button>
  )
}

function TripForm({ trip, nextPosition, onDone }: { trip: ReadyTrip | null; nextPosition: number; onDone: () => void }) {
  const cities = useCities().data ?? []
  const interests = useInterests().data ?? []
  const save = useSaveTemplate()
  const toast = useToast()
  const [f, setF] = useState({
    title: trip?.title ?? '',
    summary: trip?.summary ?? '',
    days: trip?.days ?? 7,
    budget_level: (trip?.budget_level ?? 'mid') as 'low' | 'mid' | 'high',
    city_ids: trip?.cities.map((c) => c.id) ?? [],
    interest_ids: trip?.interests.map((i) => i.id) ?? [],
    image_url: trip?.image_url ?? '',
  })
  const toggle = (key: 'city_ids' | 'interest_ids', id: number) =>
    setF((s) => ({ ...s, [key]: s[key].includes(id) ? s[key].filter((x) => x !== id) : [...s[key], id] }))

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const body = { ...f, image_url: f.image_url.trim() || null, ...(trip ? {} : { position: nextPosition }) }
    save.mutate(
      { id: trip?.id, body },
      {
        onSuccess: () => {
          toast(trip ? 'Trip updated' : 'Trip added')
          onDone()
        },
        onError: (err) => toast(err.message, 'error'),
      },
    )
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-[1fr_120px_160px]">
        <TextField label="Title" required minLength={2} maxLength={120} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <TextField label="Days" type="number" min={1} max={30} required value={f.days} onChange={(e) => setF({ ...f, days: Number(e.target.value) || 1 })} />
        <Select label="Budget" value={f.budget_level} onChange={(e) => setF({ ...f, budget_level: e.target.value as 'low' | 'mid' | 'high' })}>
          <option value="low">Easy on the wallet</option>
          <option value="mid">Comfortable</option>
          <option value="high">Treat yourself</option>
        </Select>
      </div>
      <TextArea label="Summary" required maxLength={400} value={f.summary} onChange={(e) => setF({ ...f, summary: e.target.value })} />
      <fieldset>
        <legend className="mb-2 text-sm font-semibold">Cities, in visiting order</legend>
        <div className="flex flex-wrap gap-2">
          {cities.map((c) => {
            const order = f.city_ids.indexOf(c.id)
            return (
              <button
                key={c.id}
                type="button"
                aria-pressed={order >= 0}
                onClick={() => toggle('city_ids', c.id)}
                className={`rounded-full border px-3.5 py-1.5 text-sm ${order >= 0 ? 'border-terracotta bg-selected' : 'border-line-strong'}`}
              >
                {order >= 0 && <span className="mr-1.5 font-semibold text-terracotta">{order + 1}</span>}
                {c.name}
              </button>
            )
          })}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mb-2 text-sm font-semibold">Interests</legend>
        <div className="flex flex-wrap gap-2">
          {interests.map((i) => (
            <button
              key={i.id}
              type="button"
              aria-pressed={f.interest_ids.includes(i.id)}
              onClick={() => toggle('interest_ids', i.id)}
              className={`rounded-full border px-3.5 py-1.5 text-sm ${f.interest_ids.includes(i.id) ? 'border-inverse bg-inverse text-on-dark' : 'border-line-strong'}`}
            >
              {i.name}
            </button>
          ))}
        </div>
      </fieldset>
      <TextField
        label="Photo URL (optional)"
        type="url"
        placeholder="Empty uses the city’s photo"
        value={f.image_url}
        onChange={(e) => setF({ ...f, image_url: e.target.value })}
      />
      <div className="flex justify-end gap-3 pt-2">
        <Button variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" loading={save.isPending} disabled={f.city_ids.length === 0}>
          {trip ? 'Save' : 'Add trip'}
        </Button>
      </div>
    </form>
  )
}

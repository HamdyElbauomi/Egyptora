import { useCallback, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMyScans, useScan } from '@/api/scans'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon } from '@/components/ui/Icon'
import { useToast } from '@/components/ui/Toast'
import { formatDate } from '@/lib/format'
import { useOptionalTrip } from '../trips/TripLayout'
import { Camera } from './Camera'
import { AiNote } from '@/components/ui/AiNote'

/** T11 · Point the camera at a monument. A recognized photo opens the place; otherwise we say we’re not sure. */
export function ScanPage() {
  const trip = useOptionalTrip()
  const scan = useScan()
  const toast = useToast()
  const navigate = useNavigate()
  const { mutate } = scan
  const [allowTraining, setAllowTraining] = useState(false) // PRIV-005: off unless the traveler ticks it

  const onPhoto = useCallback(
    (photo: Blob) =>
      mutate(
        { photo, allowTraining },
        {
          onSuccess: (r) => {
            if (r.status === 'recognized' && r.place)
              navigate(trip ? `/trips/${trip.id}/places/${r.place.id}` : `/places/${r.place.id}`, { state: { confidence: r.confidence } })
          },
          onError: (err) => toast(err.message, 'error'),
        },
      ),
    [mutate, navigate, toast, trip, allowTraining],
  )

  const notSure = scan.data && scan.data.status !== 'recognized' ? scan.data : null

  return (
    <div className="bg-inverse text-on-dark">
      <div className="mx-auto grid max-w-[1440px] gap-8 px-4 py-6 sm:px-12 lg:min-h-[calc(100dvh-73px)] lg:grid-cols-[minmax(0,1fr)_360px] lg:px-12 lg:py-8">
        <Camera onPhoto={onPhoto} busy={scan.isPending} hint="Point at a monument — we’ll tell you its story" />
        <aside aria-live="polite" className="space-y-4">
          {notSure && (
            <div className="rounded-[20px] bg-gold-soft p-5 text-ink">
              <p className="flex items-center gap-2 font-medium">
                <Icon name="alert" size={18} /> Not sure what this is
              </p>
              <p className="mt-2 text-sm text-ink-2">{notSure.message}</p>
              <p className="mt-2 text-xs text-ink-3">
                {allowTraining ? 'You allowed us to use your photos to improve recognition.' : 'Tick the box below to let us learn from your photos.'}
              </p>
            </div>
          )}
          <Recent />
          <div className="rounded-[20px] border border-line-inverse p-5">
            <p className="text-sm font-medium">Works best with</p>
            <p className="mt-2 text-sm text-on-dark-muted">Daylight, the whole monument in frame, and no people in front of it.</p>
            <AiNote what="The photo (location and camera details removed)" tone="dark" className="mt-3" />
            <label className="mt-3 flex items-start gap-2.5 text-xs text-on-dark-muted">
              <input type="checkbox" className="mt-0.5 size-4 accent-[#b5552e]" checked={allowTraining} onChange={(e) => setAllowTraining(e.target.checked)} />
              Let Egyptora use my photos to improve monument recognition. Off by default; it applies to the photos you take next.
            </label>
          </div>
        </aside>
      </div>
    </div>
  )
}

function Recent() {
  const scans = useMyScans(1)
  const list = scans.data?.data.slice(0, 4) ?? []
  return (
    <section>
      <Eyebrow tone="light">Your scans</Eyebrow>
      <h2 className="mt-3 font-display text-[32px]">Recent</h2>
      {list.length === 0 ? (
        <p className="mt-3 text-sm text-on-dark-muted">Your scans will show up here.</p>
      ) : (
        <ul className="mt-4 space-y-2.5">
          {list.map((s) => {
            const sure = s.place_id !== null
            const body = (
              <>
                <img src={s.image_url} alt="" className="size-14 shrink-0 rounded-xl bg-white/10 object-cover" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium">{s.place_name ?? 'Not sure'}</span>
                  <span className="block text-xs text-on-dark-muted">{[s.city_name, formatDate(s.created_at.slice(0, 10))].filter(Boolean).join(' · ')}</span>
                </span>
                <span className={`shrink-0 rounded-full px-2.5 py-1 text-xs ${sure ? 'bg-card text-ink' : 'bg-gold-soft text-ink'}`}>
                  {sure && s.confidence !== null ? `${Math.round(s.confidence * 100)}% match` : 'Try closer'}
                </span>
              </>
            )
            return (
              <li key={s.id}>
                {sure ? (
                  <Link to={`/places/${s.place_id}`} className="flex items-center gap-3.5 rounded-2xl bg-white/5 p-2.5 pr-3.5 hover:bg-white/10">
                    {body}
                  </Link>
                ) : (
                  <div className="flex items-center gap-3.5 rounded-2xl bg-white/5 p-2.5 pr-3.5">{body}</div>
                )}
              </li>
            )
          })}
        </ul>
      )}
      <Link to="/scans" className="mt-3 inline-flex items-center gap-1.5 text-sm text-on-dark-muted hover:text-on-dark">
        All my scans <Icon name="arrowR" size={15} />
      </Link>
    </section>
  )
}

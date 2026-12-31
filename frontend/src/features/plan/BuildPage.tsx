import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useGenerateTrip } from '@/api/queries'
import { useAuth } from '@/auth/AuthProvider'
import { Button, ButtonLink } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Logo } from '@/components/ui/Logo'
import { useCities } from '@/api/queries'
import { plural } from '@/lib/format'
import { PHOTOS } from '@/lib/photos'
import { BUDGETS } from './draft'
import { firstOpenStep, saveDraft, toGenerateBody } from './draft'
import { usePlan } from './PlanContext'

const STAGES = [
  'Picking places that match your interests',
  'Putting them in order, with time for the road',
  'Finding the best hotel offer for each night',
  'Adding up the costs',
]

/** Builds the trip from the saved answers, then opens it. Signing in comes first if needed. */
export function BuildPage() {
  const { draft } = usePlan()
  const { session } = useAuth()
  const navigate = useNavigate()
  const generate = useGenerateTrip()
  const started = useRef(false)
  const [stage, setStage] = useState(0)
  const open = firstOpenStep(draft)
  const canBuild = session?.role === 'traveler' && !open
  const cities = useCities().data ?? []
  const summary = [
    plural(draft.days, 'day'),
    draft.suggest
      ? 'cities we suggest'
      : draft.cityIds
          .map((id) => cities.find((c) => c.id === id)?.name)
          .filter(Boolean)
          .join(', '),
    BUDGETS.find((b) => b.level === draft.budgetLevel)?.tier && `${BUDGETS.find((b) => b.level === draft.budgetLevel)?.tier} budget`,
  ]
    .filter(Boolean)
    .join(' · ')

  const { mutate } = generate
  const build = useCallback(
    () =>
      mutate(toGenerateBody(draft), {
        onSuccess: (trip) => {
          saveDraft(null)
          navigate(`/trips/${trip.id}`, { replace: true, state: { fresh: true } })
        },
      }),
    [mutate, draft, navigate],
  )

  useEffect(() => {
    if (!canBuild || started.current) return
    started.current = true
    build()
  }, [canBuild, build])

  useEffect(() => {
    const timer = setInterval(() => setStage((s) => Math.min(s + 1, STAGES.length - 1)), 1100)
    return () => clearInterval(timer)
  }, [])

  if (!session) return <Navigate to="/sign-up?next=/plan/build" replace />
  if (open) return <Navigate to={`/plan/${open}`} replace />

  return (
    <div className="flex min-h-dvh flex-col bg-canvas px-4 py-6 sm:px-12">
      <Logo size="md" />
      <main className="flex flex-1 items-center justify-center">
        {session.role !== 'traveler' ? (
          <ErrorState
            title="Trips are for traveler accounts"
            action={<ButtonLink to={session.role === 'company' ? '/company' : '/admin'}>Go to your dashboard</ButtonLink>}
          >
            You’re signed in as a {session.role}. Sign in with a traveler account to build a trip.
          </ErrorState>
        ) : generate.isError ? (
          <ErrorState
            title="We couldn’t build this trip"
            action={
              <div className="flex flex-wrap justify-center gap-3">
                <ButtonLink to="/plan/destinations" variant="outline" leadingIcon="arrowL">
                  Change answers
                </ButtonLink>
                <Button onClick={build} leadingIcon="spark">
                  Try again
                </Button>
              </div>
            }
          >
            {generate.error.message}
          </ErrorState>
        ) : (
          <div className="grid items-center gap-16 lg:grid-cols-[380px_480px]" aria-live="polite">
            <div className="relative mx-auto hidden size-[380px] lg:block" aria-hidden>
              <span className="absolute inset-x-0 top-10 mx-auto size-[360px] rounded-full bg-sand-soft" />
              <span className="absolute -top-2 right-6 size-[120px] animate-spin rounded-full border border-terracotta border-b-transparent border-l-transparent [animation-duration:3s]" />
              <img src={PHOTOS.luxor} alt="" className="arch absolute inset-x-0 top-4 mx-auto h-[420px] w-[260px] object-cover" />
            </div>
            <div>
              <Eyebrow>Almost there</Eyebrow>
              <h1 className="mt-5 font-display text-[48px] leading-[1.08] sm:text-[64px]">
                Building
                <br />
                <em>your trip…</em>
              </h1>
              {summary && <p className="mt-5 text-sm text-ink-2">{summary}</p>}
              <ul className="mt-6 space-y-1">
                {STAGES.map((text, i) => (
                  <li
                    key={text}
                    className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15px] ${i === stage ? 'bg-card font-medium text-ink' : i < stage ? 'text-ink' : 'text-ink-4'}`}
                  >
                    <span
                      className={`grid size-5 shrink-0 place-items-center rounded-full ${
                        i < stage ? 'bg-nile text-white' : i === stage ? 'border-[1.5px] border-terracotta' : 'border-[1.5px] border-line-strong'
                      }`}
                    >
                      {i < stage ? <Icon name="check" size={12} /> : i === stage && <span className="size-2 rounded-full bg-terracotta" />}
                    </span>
                    {text}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

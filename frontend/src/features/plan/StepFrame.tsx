import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '@/auth/AuthProvider'
import { Button } from '@/components/ui/Button'
import { Eyebrow } from '@/components/ui/Eyebrow'
import { Icon } from '@/components/ui/Icon'
import { Logo } from '@/components/ui/Logo'
import { STEPS, stepDone, type StepKey } from './draft'
import { usePlan } from './PlanContext'

interface StepFrameProps {
  step: StepKey
  /** the question; `italic` is its second line, set in italics */
  title: string
  italic: string
  subtitle: string
  hint: string
  /** the arched photo under the question */
  photo: string
  children: ReactNode
}

/** One planning step: top bar with the four steps, the question on the left, answers on the right, Back / Continue. */
export function StepFrame({ step, title, italic, subtitle, hint, photo, children }: StepFrameProps) {
  const { draft } = usePlan()
  const { session } = useAuth()
  const navigate = useNavigate()
  const index = STEPS.findIndex((s) => s.key === step)
  const last = index === STEPS.length - 1
  const done = stepDone(step, draft)

  const next = () => navigate(last ? '/plan/build' : `/plan/${STEPS[index + 1].key}`)
  const back = () => navigate(`/plan/${STEPS[index - 1].key}`)

  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <header className="flex h-[72px] items-center gap-6 border-b border-line px-4 sm:px-12 lg:h-20 lg:px-16">
        <Logo size="sm" />
        <Progress current={index} />
        <Link to={session ? '/trips' : '/'} className="ml-auto flex items-center gap-2 text-sm font-semibold text-ink hover:text-terracotta">
          Save &amp; exit <Icon name="x" size={18} />
        </Link>
      </header>

      <main className="mx-auto grid w-full max-w-[1440px] flex-1 gap-10 px-4 pt-8 pb-12 sm:px-12 lg:grid-cols-[400px_1fr] lg:gap-16 lg:px-16 lg:pt-14">
        <div className="flex flex-col">
          <Eyebrow>
            Step {index + 1} of {STEPS.length}
          </Eyebrow>
          <h1 className="mt-5 font-display text-[44px] leading-[1.08] sm:text-[64px]">
            {title}
            <br />
            <em>{italic}</em>
          </h1>
          <p className="mt-5 max-w-[360px] text-[17px] text-ink-2">{subtitle}</p>
          <div className="relative mt-auto hidden w-[170px] pt-12 lg:block" aria-hidden>
            <img src={photo} alt="" className="arch h-[230px] w-[170px] object-cover" />
            <span className="absolute -right-6 bottom-3 size-4 rounded-full bg-terracotta" />
          </div>
        </div>
        <div className="min-w-0">{children}</div>
      </main>

      <footer className="sticky bottom-0 z-10 border-t border-line bg-card">
        <div className="mx-auto flex max-w-[1440px] items-center gap-4 px-4 py-4 sm:px-12 lg:h-[104px] lg:px-16">
          {index > 0 && (
            <Button variant="outline" size="lg" icon="arrowL" onClick={back}>
              Back
            </Button>
          )}
          <p className="ml-auto hidden text-sm text-ink-3 sm:block">{hint}</p>
          <Button className="ml-auto sm:ml-4" size="lg" onClick={next} disabled={!done} icon={last ? 'spark' : 'arrowR'}>
            {last ? 'Build my trip' : 'Continue'}
          </Button>
        </div>
      </footer>
    </div>
  )
}

/** "01 Interests  02 Budget …" with a bar over each step; done and current steps are terracotta. */
function Progress({ current }: { current: number }) {
  const { draft } = usePlan()
  return (
    <nav aria-label="Steps" className="mx-auto hidden gap-2 md:flex">
      {STEPS.map((s, i) => {
        const reachable = STEPS.slice(0, i).every((p) => stepDone(p.key, draft))
        const label = (
          <>
            <span className={`block h-0.5 w-[120px] rounded-full ${i <= current ? 'bg-terracotta' : 'bg-sand'}`} />
            <span className={`mt-2.5 block text-xs ${i === current ? 'text-ink' : i < current ? 'text-terracotta' : 'text-ink-4'}`}>
              {String(i + 1).padStart(2, '0')} {s.title}
            </span>
          </>
        )
        return reachable && i !== current ? (
          <Link key={s.key} to={`/plan/${s.key}`} className="hover:opacity-80">
            {label}
          </Link>
        ) : (
          <div key={s.key} aria-current={i === current ? 'step' : undefined}>
            {label}
          </div>
        )
      })}
    </nav>
  )
}

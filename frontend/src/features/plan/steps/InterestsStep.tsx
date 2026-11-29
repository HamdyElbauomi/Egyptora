import { useInterests } from '@/api/queries'
import { Button } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { toggleId } from '../draft'
import { isIconName } from '@/components/ui/icons'
import { PHOTOS } from '@/lib/photos'
import { usePlan } from '../PlanContext'
import { StepFrame } from '../StepFrame'

export function InterestsStep() {
  const { draft, update } = usePlan()
  const interests = useInterests()

  return (
    <StepFrame
      step="interests"
      title="What do"
      italic="you enjoy?"
      photo={PHOTOS.luxor}
      subtitle="Pick as many as you like — we’ll balance the days around them."
      hint={draft.interestIds.length ? `${draft.interestIds.length} selected` : 'Choose at least one'}
    >
      {interests.isPending ? (
        <PageLoader />
      ) : interests.isError ? (
        <ErrorState title="We couldn’t load the interests" action={<Button onClick={() => interests.refetch()}>Try again</Button>}>
          Check your connection and try again.
        </ErrorState>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            {interests.data.map((interest) => {
              const selected = draft.interestIds.includes(interest.id)
              return (
                <button
                  key={interest.id}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => update({ interestIds: toggleId(draft.interestIds, interest.id) })}
                  className={`relative flex min-h-[180px] flex-col items-start rounded-[20px] border p-5 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-terracotta sm:p-6 ${
                    selected ? 'border-terracotta bg-selected' : 'border-line bg-card hover:border-line-strong'
                  }`}
                >
                  <span className={`grid size-12 place-items-center rounded-full ${selected ? 'bg-terracotta text-white' : 'bg-muted text-ink'}`}>
                    <Icon name={isIconName(interest.icon) ? interest.icon : 'spark'} size={22} />
                  </span>
                  <span
                    className={`absolute top-6 right-6 grid size-6 place-items-center rounded-full ${selected ? 'bg-terracotta text-white' : 'border-[1.5px] border-line-strong'}`}
                  >
                    {selected && <Icon name="check" size={14} />}
                  </span>
                  <span className="mt-5 text-lg leading-snug font-semibold text-ink">{interest.name}</span>
                  {interest.description && <span className="mt-1.5 text-sm leading-normal text-ink-2">{interest.description}</span>}
                </button>
              )
            })}
          </div>
          <p className="mt-4 flex items-center gap-3 rounded-2xl bg-nile-soft px-5 py-3.5 text-sm text-ink-2">
            <Icon name="spark" size={16} className="shrink-0 text-ink" />
            Not sure? Pick two or three — you can add more later just by asking in chat.
          </p>
        </>
      )}
    </StepFrame>
  )
}

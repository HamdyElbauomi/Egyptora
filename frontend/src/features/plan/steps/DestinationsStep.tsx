import { useCities } from '@/api/queries'
import { Button } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { Icon } from '@/components/ui/Icon'
import { PageLoader } from '@/components/ui/Spinner'
import { plural } from '@/lib/format'
import { PHOTOS, cityPhoto } from '@/lib/photos'
import { toggleId } from '../draft'
import { usePlan } from '../PlanContext'
import { StepFrame } from '../StepFrame'

export function DestinationsStep() {
  const { draft, update } = usePlan()
  const cities = useCities()
  const full = draft.cityIds.length >= draft.days

  const hint = draft.suggest
    ? 'We’ll choose the route for you'
    : draft.cityIds.length > draft.days
      ? `Pick at most ${plural(draft.days, 'place')} for ${plural(draft.days, 'day')}`
      : draft.cityIds.length > 1
        ? 'We’ll visit them in the order you picked them'
        : draft.cityIds.length
          ? 'Almost done'
          : 'Choose a place, or let us suggest'

  return (
    <StepFrame
      step="destinations"
      title="Where would"
      italic="you like to go?"
      photo={PHOTOS.alexandria}
      subtitle="Pick places you already have in mind — or let us suggest the route."
      hint={hint}
    >
      <div
        className={`flex flex-wrap items-center gap-4 rounded-[20px] border border-dashed p-5 transition-colors ${
          draft.suggest ? 'border-terracotta bg-selected' : 'border-line-strong'
        }`}
      >
        <span className={`grid size-12 shrink-0 place-items-center rounded-full ${draft.suggest ? 'bg-terracotta text-white' : 'bg-muted text-ink'}`}>
          <Icon name="spark" size={20} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold">Not sure — suggest for me</p>
          <p className="mt-0.5 text-sm text-ink-2">We’ll pick cities that fit your interests and {plural(draft.days, 'day')}.</p>
        </div>
        <Button
          size="sm"
          variant={draft.suggest ? 'primary' : 'outline'}
          leadingIcon={draft.suggest ? 'check' : undefined}
          aria-pressed={draft.suggest}
          onClick={() => update({ suggest: !draft.suggest })}
        >
          {draft.suggest ? 'Suggesting' : 'Suggest'}
        </Button>
      </div>

      <p className="mt-6 mb-3 text-sm font-medium">Or choose places</p>
      {cities.isPending ? (
        <PageLoader />
      ) : cities.isError ? (
        <ErrorState title="We couldn’t load the places" action={<Button onClick={() => cities.refetch()}>Try again</Button>} />
      ) : (
        <div className={`grid gap-3 sm:grid-cols-2 xl:grid-cols-3 ${draft.suggest ? 'opacity-60' : ''}`}>
          {cities.data.map((city) => {
            const order = draft.suggest ? -1 : draft.cityIds.indexOf(city.id)
            const checked = order >= 0
            const blocked = !draft.suggest && !checked && full
            return (
              <button
                key={city.id}
                type="button"
                role="checkbox"
                aria-checked={checked}
                aria-disabled={blocked || undefined}
                title={blocked ? `A ${plural(draft.days, 'day')} trip fits up to ${plural(draft.days, 'place')}` : undefined}
                onClick={() => {
                  if (draft.suggest) {
                    // leaving "suggest" keeps earlier picks and adds this one
                    const ids = draft.cityIds.includes(city.id) ? draft.cityIds : [...draft.cityIds, city.id]
                    update({ suggest: false, cityIds: ids.slice(-draft.days) })
                  } else if (!blocked) update({ cityIds: toggleId(draft.cityIds, city.id) })
                }}
                className={`flex items-center gap-4 rounded-2xl border p-2.5 pr-4 text-left transition-colors ${
                  checked ? 'border-terracotta bg-selected' : 'border-line bg-card hover:border-line-strong'
                } ${blocked ? 'cursor-not-allowed opacity-60' : ''}`}
              >
                <img src={city.image_url || cityPhoto(city.name)} alt="" className="size-16 shrink-0 rounded-xl object-cover" />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold">{city.name}</span>
                  {city.description && <span className="mt-0.5 line-clamp-2 block text-xs text-ink-2">{city.description}</span>}
                </span>
                <span
                  className={`grid size-7 shrink-0 place-items-center rounded-full text-xs font-semibold ${
                    checked ? 'bg-terracotta text-white' : 'border-[1.5px] border-line-strong'
                  }`}
                >
                  {checked && order + 1}
                </span>
              </button>
            )
          })}
        </div>
      )}
    </StepFrame>
  )
}

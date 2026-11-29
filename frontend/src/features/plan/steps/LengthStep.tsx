import { Icon } from '@/components/ui/Icon'
import { PHOTOS } from '@/lib/photos'
import { clampDays, lengthHint, MAX_DAYS, MIN_DAYS } from '../draft'
import { usePlan } from '../PlanContext'
import { StepFrame } from '../StepFrame'

const QUICK = [
  { label: 'Weekend · 3', days: 3 },
  { label: '5 days', days: 5 },
  { label: 'A week · 7', days: 7 },
  { label: '10 days', days: 10 },
  { label: 'Two weeks · 14', days: 14 },
]

function today(): string {
  const d = new Date()
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}

export function LengthStep() {
  const { draft, update } = usePlan()
  const setDays = (days: number) => update({ days: clampDays(days) })

  return (
    <StepFrame
      step="length"
      title="How many days"
      italic="do you have?"
      photo={PHOTOS.aswan}
      subtitle="Count full days on the ground. We’ll plan travel between cities for you."
      hint="Travel days between cities are included"
    >
      <div className="flex flex-col items-center rounded-[20px] border border-line bg-card px-6 py-10 sm:py-12">
        <div className="flex items-center gap-10 sm:gap-16">
          <button
            type="button"
            aria-label="One day less"
            onClick={() => setDays(draft.days - 1)}
            disabled={draft.days <= MIN_DAYS}
            className="grid size-16 place-items-center rounded-full border border-line-strong text-ink hover:border-line-muted disabled:opacity-40"
          >
            <Icon name="minus" size={22} />
          </button>
          <span aria-live="polite" className="w-28 text-center font-display text-[120px] leading-[0.9]">
            {draft.days}
          </span>
          <button
            type="button"
            aria-label="One more day"
            onClick={() => setDays(draft.days + 1)}
            disabled={draft.days >= MAX_DAYS}
            className="grid size-16 place-items-center rounded-full bg-inverse text-on-dark hover:bg-black disabled:opacity-40"
          >
            <Icon name="plus" size={22} />
          </button>
        </div>
        <p className="eyebrow mt-4 text-terracotta">{draft.days === 1 ? 'Day' : 'Days'} in Egypt</p>
        <p className="mt-4 text-center text-sm text-ink-3">{lengthHint(draft.days)}</p>
      </div>

      <p className="mt-6 text-sm font-medium">Quick pick</p>
      <div className="mt-2.5 flex flex-wrap gap-2">
        {QUICK.map((q) => (
          <button
            key={q.days}
            type="button"
            aria-pressed={draft.days === q.days}
            onClick={() => setDays(q.days)}
            className={`rounded-full border px-4 py-2 text-sm transition-colors ${
              draft.days === q.days ? 'border-inverse bg-inverse text-on-dark' : 'border-line-strong bg-card text-ink hover:border-line-muted'
            }`}
          >
            {q.label}
          </button>
        ))}
      </div>

      <div className="mt-6 flex flex-col gap-4 rounded-[20px] border border-line bg-card p-6 sm:flex-row sm:items-center">
        <div className="flex-1">
          <p className="text-lg font-semibold">Start date (optional)</p>
          <p className="mt-1 text-sm text-ink-3">Add it now or later — we’ll use it for opening hours and hotel prices.</p>
        </div>
        <label className="block sm:w-[320px]">
          <span className="mb-2 block text-sm font-medium">From</span>
          <span className="flex h-[52px] items-center gap-3 rounded-xl border border-line-strong bg-canvas px-4 focus-within:border-terracotta focus-within:ring-1 focus-within:ring-terracotta">
            <Icon name="cal" size={18} className="text-ink-3" />
            <input
              type="date"
              min={today()}
              value={draft.startDate ?? ''}
              onChange={(e) => update({ startDate: e.target.value || null })}
              className="h-full w-full bg-transparent text-base outline-none"
            />
          </span>
        </label>
      </div>
    </StepFrame>
  )
}

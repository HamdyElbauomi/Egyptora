import { useState } from 'react'
import { useCities } from '@/api/queries'
import { formatNumber, plural } from '@/lib/format'
import { PHOTOS } from '@/lib/photos'
import { BUDGETS, tierForAmount } from '../draft'
import { usePlan } from '../PlanContext'
import { StepFrame } from '../StepFrame'

/** Rough split of a trip budget, for the "what it usually covers" bar. */
const SPLIT = [
  { label: 'Hotels', share: 0.52, color: 'bg-terracotta' },
  { label: 'Transport', share: 0.2, color: 'bg-sand' },
  { label: 'Tickets', share: 0.18, color: 'bg-nile' },
  { label: 'Food & extras', share: 0.1, color: 'bg-sand-soft' },
]

export function BudgetStep() {
  const { draft, update } = usePlan()
  const cities = useCities()
  const [amount, setAmount] = useState(draft.budgetTotal ? draft.budgetTotal.toLocaleString('en-US') : '')

  const onAmount = (text: string) => {
    const digits = text.replace(/[^\d]/g, '').slice(0, 9)
    setAmount(digits ? Number(digits).toLocaleString('en-US') : '')
    if (!digits) {
      update({ budgetTotal: null })
      return
    }
    const value = Number(digits)
    update({ budgetTotal: value, budgetLevel: tierForAmount(value) })
  }

  const total = draft.budgetTotal ?? BUDGETS.find((b) => b.level === draft.budgetLevel)?.typical
  const places = draft.suggest ? null : draft.cityIds.filter((id) => cities.data?.some((c) => c.id === id)).length

  return (
    <StepFrame
      step="budget"
      title="What’s your"
      italic="budget?"
      photo={PHOTOS.abuSimbel}
      subtitle="Per person, for the whole trip — hotels, transport and tickets included."
      hint="You can fine-tune this later in chat"
    >
      <div role="radiogroup" aria-label="Budget" className="grid gap-4 md:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3">
        {BUDGETS.map((b) => {
          const selected = draft.budgetLevel === b.level
          return (
            <button
              key={b.level}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => {
                update({ budgetLevel: b.level, budgetTotal: null })
                setAmount('')
              }}
              className={`relative rounded-[20px] border p-6 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-terracotta ${
                selected ? 'border-inverse bg-inverse text-on-dark' : 'border-line bg-card hover:border-line-strong'
              }`}
            >
              <span className={`inline-block rounded-full px-2.5 py-1 text-xs font-medium ${selected ? 'bg-gold-soft text-ink' : 'bg-muted text-ink-2'}`}>
                {b.level === 'mid' ? 'Most picked' : 'Per person'}
              </span>
              <span
                className={`absolute top-6 right-6 grid size-5 place-items-center rounded-full border-[1.5px] ${selected ? 'border-on-dark bg-card' : 'border-line-muted'}`}
              >
                {selected && <span className="size-2.5 rounded-full bg-terracotta" />}
              </span>
              <span className="mt-5 block font-display text-[26px] leading-tight">{b.tier}</span>
              <span className={`mt-3 block text-lg font-semibold ${selected ? 'text-gold-light' : 'text-terracotta'}`}>{b.price}</span>
              <span className={`mt-4 block text-sm leading-normal ${selected ? 'text-on-dark-muted' : 'text-ink-2'}`}>{b.description}</span>
            </button>
          )
        })}
      </div>

      <div className="mt-4 flex flex-col gap-4 rounded-[20px] border border-line bg-card p-6 sm:flex-row sm:items-center lg:max-w-[620px]">
        <div className="flex-1">
          <p className="font-semibold">Or type an exact amount</p>
          <p className="mt-1 text-sm text-ink-3">EGP per person, for the whole trip</p>
        </div>
        <label className="block sm:w-[320px]">
          <span className="mb-2 block text-sm font-medium">Amount</span>
          <input
            inputMode="numeric"
            placeholder="e.g. 15,000"
            value={amount}
            onChange={(e) => onAmount(e.target.value)}
            className="h-[52px] w-full rounded-xl border border-line-strong bg-canvas px-4 text-base outline-none placeholder:text-ink-4 focus:border-terracotta focus:ring-1 focus:ring-terracotta"
          />
        </label>
      </div>

      {total && (
        <div className="mt-4 rounded-[20px] bg-muted p-6">
          <div className="flex flex-wrap justify-between gap-2 text-sm">
            <p className="font-semibold">What EGP {formatNumber(total)} usually covers</p>
            <p className="text-ink-3">
              {plural(draft.days, 'day')}
              {places ? ` · ${plural(places, 'city', 'cities')}` : ''}
            </p>
          </div>
          <div className="mt-4 flex h-2.5 gap-1">
            {SPLIT.map((s) => (
              <span key={s.label} className={`rounded-full ${s.color}`} style={{ flexGrow: s.share }} />
            ))}
          </div>
          <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-ink-2">
            {SPLIT.map((s) => (
              <li key={s.label} className="flex items-center gap-2">
                <span className={`size-2 rounded-full ${s.color}`} />
                {s.label} {Math.round(s.share * 100)}%
              </li>
            ))}
          </ul>
        </div>
      )}
    </StepFrame>
  )
}

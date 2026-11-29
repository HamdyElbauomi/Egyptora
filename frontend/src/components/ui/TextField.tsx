import { useId, type InputHTMLAttributes, type ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  hint?: ReactNode
  error?: string
  /** text shown inside the field before the value, e.g. "EGP" */
  prefix?: string
  /** icon at the start of the field */
  icon?: IconName
}

export function TextField({ label, hint, error, prefix, icon, className = '', ...input }: TextFieldProps) {
  const id = useId()
  const hintId = `${id}-hint`
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-2 block text-sm font-semibold text-ink">
        {label}
      </label>
      <div
        className={`flex h-[52px] items-center gap-2 rounded-xl border bg-card px-4 transition-colors focus-within:border-terracotta focus-within:ring-1 focus-within:ring-terracotta ${
          error ? 'border-terracotta' : 'border-line-strong'
        }`}
      >
        {icon && <Icon name={icon} size={18} className="shrink-0 text-ink-3" />}
        {prefix && <span className="text-[15px] font-semibold text-ink-3">{prefix}</span>}
        <input
          id={id}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={hint || error ? hintId : undefined}
          className="h-full w-full min-w-0 bg-transparent text-base text-ink outline-none placeholder:text-ink-4"
          {...input}
        />
      </div>
      {(error || hint) && (
        <p id={hintId} className={`mt-2 text-sm ${error ? 'font-semibold text-terracotta' : 'text-ink-3'}`}>
          {error ?? hint}
        </p>
      )}
    </div>
  )
}

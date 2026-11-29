import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Icon, type IconName } from './Icon'
import { Spinner } from './Spinner'

/** primary and dark: ink pill · accent: terracotta pill · outline: sand border · light: on photos · ghost: text only */
type Variant = 'primary' | 'accent' | 'outline' | 'dark' | 'light' | 'ghost'
type Size = 'lg' | 'md' | 'sm'

const variants: Record<Variant, string> = {
  primary: 'bg-inverse text-on-dark hover:bg-black',
  dark: 'bg-inverse text-on-dark hover:bg-black',
  accent: 'bg-terracotta text-on-dark hover:bg-terracotta-strong',
  outline: 'border border-line-strong bg-transparent text-ink hover:border-line-muted hover:bg-card',
  light: 'bg-card text-ink hover:bg-white',
  ghost: 'text-ink hover:text-terracotta',
}

const sizes: Record<Size, string> = {
  lg: 'h-14 gap-2.5 px-8 text-base',
  md: 'h-[46px] gap-2 px-6 text-[15px]',
  sm: 'h-9 gap-1.5 px-4 text-[13px]',
}

interface Common {
  variant?: Variant
  size?: Size
  icon?: IconName
  /** icon placed before the text instead of after it */
  leadingIcon?: IconName
  loading?: boolean
  className?: string
  children: ReactNode
}

function classes({ variant = 'primary', size = 'md', className = '' }: Common) {
  return [
    'inline-flex items-center justify-center rounded-full font-semibold leading-none whitespace-nowrap transition-colors',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-terracotta',
    'disabled:opacity-50',
    variants[variant],
    variant === 'ghost' ? `${size === 'sm' ? 'gap-1.5 text-[13px]' : 'gap-2 text-[15px]'} px-0 py-1` : sizes[size],
    className,
  ].join(' ')
}

function Content({ icon, leadingIcon, loading, children, size = 'md' }: Common) {
  const iconSize = size === 'lg' ? 20 : size === 'md' ? 18 : 16
  return (
    <>
      {loading ? <Spinner size={iconSize} /> : leadingIcon && <Icon name={leadingIcon} size={iconSize} />}
      <span>{children}</span>
      {icon && <Icon name={icon} size={iconSize} />}
    </>
  )
}

export function Button(props: Common & Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children' | 'className'>) {
  const { variant, size, icon, leadingIcon, loading, className, children, disabled, ...rest } = props
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      className={classes({ variant, size, className, children })}
    >
      <Content {...{ icon, leadingIcon, loading, size, children }} />
    </button>
  )
}

export function ButtonLink(props: Common & { to: string }) {
  const { to, variant, size, icon, leadingIcon, className, children } = props
  return (
    <Link to={to} className={classes({ variant, size, className, children })}>
      <Content {...{ icon, leadingIcon, size, children }} />
    </Link>
  )
}

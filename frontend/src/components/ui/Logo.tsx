import { Link } from 'react-router-dom'

const sizes = {
  lg: { mark: 34, text: 'text-[28px]' },
  md: { mark: 30, text: 'text-[24px]' },
  sm: { mark: 28, text: 'text-[22px]' },
}

/** The pyramid-and-sun mark with the wordmark. `tone="light"` is for photos and dark panels. */
export function Logo({ size = 'lg', to = '/', tone = 'dark' }: { size?: keyof typeof sizes; to?: string; tone?: 'dark' | 'light' }) {
  const s = sizes[size]
  const ink = tone === 'light' ? 'text-on-dark' : 'text-ink'
  return (
    <Link to={to} className={`inline-flex items-center gap-2.5 rounded-lg ${ink}`} aria-label="Egyptora home">
      <LogoMark size={s.mark} />
      <span className={`font-display ${s.text} leading-none font-medium`}>Egyptora</span>
    </Link>
  )
}

export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden>
      <circle cx="22.5" cy="9" r="3.5" fill="var(--color-terracotta)" />
      <path d="M3 27L13 8L23 27Z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M13 8L16.5 27" stroke="currentColor" strokeWidth="1.6" />
      <path d="M1.5 27H30.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}

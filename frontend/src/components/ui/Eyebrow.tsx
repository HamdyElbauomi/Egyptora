import type { ReactNode } from 'react'

/** A short rule and spaced capitals above a title: "—— EXPLORE EGYPT". */
export function Eyebrow({ children, tone = 'accent', className = '' }: { children: ReactNode; tone?: 'accent' | 'light'; className?: string }) {
  const color = tone === 'light' ? 'text-on-dark' : 'text-terracotta'
  return (
    <p className={`eyebrow flex items-center gap-3 ${color} ${className}`}>
      <span aria-hidden className="h-px w-8 bg-current" />
      {children}
    </p>
  )
}

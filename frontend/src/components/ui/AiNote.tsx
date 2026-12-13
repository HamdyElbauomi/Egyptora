import { Link } from 'react-router-dom'
import { useAuth } from '@/auth/AuthProvider'

/**
 * PRIV-003: tells the traveler, next to each AI feature, that what they type or photograph goes to the AI provider
 * (or that the AI is off and Egyptora's rules answer), with links to the privacy policy and the switch.
 */
export function AiNote({ what, tone = 'light', className = '' }: { what: string; tone?: 'light' | 'dark'; className?: string }) {
  const { user } = useAuth()
  const muted = tone === 'dark' ? 'text-on-dark-muted' : 'text-ink-3'
  const link = tone === 'dark' ? 'font-semibold text-on-dark underline' : 'font-semibold text-ink-2 underline hover:text-ink'
  if (user && !user.ai_enabled)
    return (
      <p className={`text-xs ${muted} ${className}`}>
        AI is off for your account: Egyptora’s own rules answer, and nothing is sent to the AI provider.{' '}
        <Link to="/account" className={link}>
          Turn it on
        </Link>
      </p>
    )
  return (
    <p className={`text-xs ${muted} ${className}`}>
      {what} is sent to our AI provider to answer, without your name or email.{' '}
      <Link to="/privacy" className={link}>
        Privacy
      </Link>
      {user && (
        <>
          {' · '}
          <Link to="/account" className={link}>
            Turn AI off
          </Link>
        </>
      )}
    </p>
  )
}

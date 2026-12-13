import { useAcceptTerms } from '@/api/account'
import { useAuth } from '@/auth/AuthProvider'
import { Link } from 'react-router-dom'
import { Icon } from '@/components/ui/Icon'
import { useToast } from '@/components/ui/Toast'

/** PRIV-001: the terms or privacy policy changed since this account accepted them (or it is older than them). */
export function TermsBanner() {
  const { user } = useAuth()
  const accept = useAcceptTerms()
  const toast = useToast()
  if (!user?.needs_terms) return null
  return (
    <div role="status" className="border-b border-line bg-gold-soft print:hidden">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 text-sm sm:px-12">
        <Icon name="file" size={18} className="shrink-0 text-terracotta-strong" />
        <p className="flex-1">
          We updated our{' '}
          <Link to="/terms" target="_blank" className="font-semibold underline">
            terms of service
          </Link>{' '}
          and{' '}
          <Link to="/privacy" target="_blank" className="font-semibold underline">
            privacy policy
          </Link>
          . Please read and accept them to keep using Egyptora.
        </p>
        <button
          type="button"
          disabled={accept.isPending}
          onClick={() => accept.mutate(undefined, { onError: (err) => toast(err.message, 'error') })}
          className="font-semibold text-terracotta-strong hover:underline disabled:opacity-60"
        >
          I accept
        </button>
      </div>
    </div>
  )
}

import { useResendVerification } from '@/api/account'
import { useAuth } from '@/auth/AuthProvider'
import { Icon } from '@/components/ui/Icon'
import { useToast } from '@/components/ui/Toast'

/** Asks travelers and companies to confirm their email (needed to book, or to be approved). Hidden once done. */
export function VerifyEmailBanner() {
  const { user } = useAuth()
  const resend = useResendVerification()
  const toast = useToast()
  if (!user || user.email_verified || user.role === 'admin') return null
  const why = user.role === 'company' ? 'before we can approve your company' : 'before you can book a hotel'
  return (
    <div role="status" className="border-b border-line bg-sand-soft print:hidden">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 text-sm sm:px-12">
        <Icon name="alert" size={18} className="shrink-0 text-terracotta-strong" />
        <p className="flex-1">
          Please confirm your email, {why}. We sent a link to <strong className="font-semibold">{user.email}</strong>.
        </p>
        <button
          type="button"
          disabled={resend.isPending || resend.isSuccess}
          onClick={() =>
            resend.mutate(undefined, {
              onSuccess: (r) => toast(r.detail),
              onError: (err) => toast(err.message, 'error'),
            })
          }
          className="font-semibold text-terracotta-strong hover:underline disabled:opacity-60"
        >
          {resend.isSuccess ? 'Link sent' : 'Send the link again'}
        </button>
      </div>
    </div>
  )
}

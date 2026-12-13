import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useDeleteAccount, useDownloadMyData } from '@/api/account'
import { useAuth } from '@/auth/AuthProvider'
import { Button } from '@/components/ui/Button'
import { Dialog } from '@/components/ui/Dialog'
import { TextField } from '@/components/ui/TextField'
import { useToast } from '@/components/ui/Toast'

const section = 'rounded-[22px] border border-line bg-card p-6 sm:p-7'

/** PRIV-002: the traveler's own data: download it, or delete the account. */
export function AccountPage() {
  const { user } = useAuth()
  const download = useDownloadMyData()
  const toast = useToast()
  const [deleting, setDeleting] = useState(false)

  return (
    <>
      <h1 className="font-display text-[34px] leading-tight sm:text-[44px]">Account &amp; privacy</h1>
      <p className="mt-2 text-[17px] text-ink-2">
        Signed in as {user?.name} ({user?.email}).
      </p>
      <div className="mt-8 grid max-w-3xl gap-5">
        <section className={section}>
          <h2 className="text-lg font-bold">Your data</h2>
          <p className="mt-1.5 text-[15px] text-ink-2">
            One file with everything we keep about you: your profile, trips and chats, scans, bookings, payments, reviews and searches.
          </p>
          <Button
            className="mt-4"
            variant="outline"
            leadingIcon="download"
            loading={download.isPending}
            onClick={() => download.mutate(undefined, { onError: (err) => toast(err.message, 'error') })}
          >
            Download my data
          </Button>
        </section>
        <section className={section}>
          <h2 className="text-lg font-bold">Delete my account</h2>
          <p className="mt-1.5 text-[15px] text-ink-2">
            Your trips, chats, scans, reviews and searches are deleted at once and you are signed out everywhere. Bookings waiting on a company are cancelled.
            Paid bookings stay with the company for its accounts, without your name or phone number. You can’t delete the account while a paid stay is still
            ahead.
          </p>
          <Button className="mt-4" variant="outline" onClick={() => setDeleting(true)}>
            Delete my account…
          </Button>
        </section>
      </div>
      <p className="mt-6 max-w-3xl text-sm text-ink-3">
        How we use your data:{' '}
        <Link to="/privacy" className="font-semibold text-terracotta-strong hover:underline">
          privacy policy
        </Link>
        {' · '}
        <Link to="/terms" className="font-semibold text-terracotta-strong hover:underline">
          terms of service
        </Link>
        {' · '}
        <Link to="/refunds" className="font-semibold text-terracotta-strong hover:underline">
          booking and refund policy
        </Link>
      </p>
      <DeleteDialog open={deleting} onClose={() => setDeleting(false)} />
    </>
  )
}

function DeleteDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const remove = useDeleteAccount()
  const { signOut } = useAuth()
  const toast = useToast()
  const [password, setPassword] = useState('')
  const close = () => {
    setPassword('')
    onClose()
  }
  return (
    <Dialog
      open={open}
      onClose={close}
      title="Delete your account?"
      description="This can’t be undone. Download your data first if you want to keep it."
      footer={
        <>
          <Button variant="outline" onClick={close}>
            Keep my account
          </Button>
          <Button
            variant="accent"
            loading={remove.isPending}
            disabled={password.length === 0}
            onClick={() =>
              remove.mutate(password, {
                onSuccess: () => {
                  signOut()
                  window.location.replace('/') // a fresh start: nothing of the deleted account stays in memory
                },
                onError: (err) => toast(err.message, 'error'),
              })
            }
          >
            Delete account
          </Button>
        </>
      }
    >
      <TextField label="Your password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
    </Dialog>
  )
}

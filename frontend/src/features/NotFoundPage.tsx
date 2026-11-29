import { useAuth } from '@/auth/AuthProvider'
import { ButtonLink } from '@/components/ui/Button'
import { Logo } from '@/components/ui/Logo'
import { PHOTOS } from '@/lib/photos'

/** T17 · Page not found. */
export function NotFoundPage() {
  const { session } = useAuth()
  return (
    <div className="flex min-h-dvh flex-col bg-canvas px-4 py-6 sm:px-12">
      <Logo size="sm" />
      <main className="flex flex-1 items-center justify-center py-10">
        <div className="flex flex-wrap items-center justify-center gap-10 sm:gap-16">
          <img src={PHOTOS.siwa} alt="" className="arch h-[300px] w-[220px] object-cover sm:h-[420px] sm:w-[300px]" />
          <div>
            <p className="font-display text-[96px] leading-none text-terracotta sm:text-[140px]">404</p>
            <h1 className="mt-2 font-display text-[36px] leading-tight sm:text-[44px]">
              This page is lost
              <br />
              <em>in the desert.</em>
            </h1>
            <p className="mt-4 text-ink-2">The link may be old, or the trip was deleted.</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <ButtonLink to="/" icon="arrowL">
                Back to home
              </ButtonLink>
              {session?.role === 'traveler' && (
                <ButtonLink to="/trips" variant="outline">
                  My trips
                </ButtonLink>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}

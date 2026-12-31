import { useLayoutEffect } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

/** Opens each new page at its top; without it a page opens as far down as the last one was scrolled.
    The browser's Back keeps its own position, and links to a part of a page (#share) still go there. */
export function ScrollToTop() {
  const { pathname, hash } = useLocation()
  const type = useNavigationType()
  useLayoutEffect(() => {
    if (type !== 'POP' && !hash) window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname, hash, type])
  return null
}

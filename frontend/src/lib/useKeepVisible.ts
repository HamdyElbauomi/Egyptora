import { useEffect, useRef } from 'react'

/** For a row of buttons that scrolls sideways on a phone: keeps the chosen one in view, also when the page opens on it. */
export function useKeepVisible<T extends HTMLElement>(chosen: unknown) {
  const row = useRef<T>(null)
  useEffect(() => {
    const el = row.current
    const button = el?.querySelector<HTMLElement>('[aria-current]')
    if (!el || !button) return
    const offset = button.getBoundingClientRect().left - el.getBoundingClientRect().left
    el.scrollLeft += offset - (el.clientWidth - button.offsetWidth) / 2
  }, [chosen])
  return row
}

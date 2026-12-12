import { describe, expect, it } from 'vitest'
import { formatDeadline } from './format'

describe('formatDeadline (BL-002)', () => {
  it('shows deadlines in Egypt time, whatever the browser’s time zone', () => {
    expect(formatDeadline('2026-12-12T22:30:00Z')).toBe('13 Dec, 00:30') // winter, UTC+2
    expect(formatDeadline('2026-07-01T21:30:00Z')).toBe('2 Jul, 00:30') // summer time, UTC+3
  })

  it('is empty without a deadline', () => {
    expect(formatDeadline(null)).toBe('')
  })
})

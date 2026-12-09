import { describe, it, expect } from 'vitest'
import { parseDateOnly, formatDateOnly } from '../formatting'

// These assert the LOCAL calendar date, so they catch the UTC-midnight
// off-by-one whenever the runner's timezone is west of UTC (for example
// TZ=America/Chicago). Under TZ=UTC the old and new parsing agree.
describe('parseDateOnly', () => {
  it('parses YYYY-MM-DD as local midnight on that day', () => {
    const d = parseDateOnly('2026-01-15')
    expect(d.getFullYear()).toBe(2026)
    expect(d.getMonth()).toBe(0)
    expect(d.getDate()).toBe(15)
    expect(d.getHours()).toBe(0)
  })

  it('returns null for empty or unparseable values', () => {
    expect(parseDateOnly(null)).toBeNull()
    expect(parseDateOnly('')).toBeNull()
    expect(parseDateOnly('not a date')).toBeNull()
    expect(parseDateOnly(new Date('nope'))).toBeNull()
  })

  it('passes Date objects through', () => {
    const d = new Date(2026, 5, 1)
    expect(parseDateOnly(d)).toBe(d)
  })

  it('hands datetime strings to parseDateTime (naive = UTC)', () => {
    const d = parseDateOnly('2026-01-15T12:00:00')
    expect(d.getTime()).toBe(Date.UTC(2026, 0, 15, 12))
  })
})

describe('formatDateOnly', () => {
  it('formats the same calendar day the server sent', () => {
    expect(formatDateOnly('2026-01-15')).toBe(new Date(2026, 0, 15).toLocaleDateString())
  })

  it('passes options through', () => {
    const opts = { month: 'short', day: 'numeric' }
    expect(formatDateOnly('2026-03-01', opts)).toBe(
      new Date(2026, 2, 1).toLocaleDateString(undefined, opts),
    )
  })

  it('returns the fallback when empty', () => {
    expect(formatDateOnly(null, undefined, '-')).toBe('-')
    expect(formatDateOnly(undefined)).toBe('')
  })
})

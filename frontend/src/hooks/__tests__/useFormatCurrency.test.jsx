import { act, renderHook } from '@testing-library/react'
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { useFormatCurrency } from '../useFormatCurrency'
import { LocaleProvider, useLocale } from '../../contexts/LocaleContext'
import { setLocaleDefaults } from '../../lib/number'

// Reset module-level defaults before each test
beforeEach(() => {
  setLocaleDefaults('USD', 'en-US')
})

const wrapper = ({ children }) => <LocaleProvider>{children}</LocaleProvider>

describe('useFormatCurrency', () => {
  it('constructs one formatter per precision across 50 rows', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    const Original = Intl.NumberFormat
    const formatter = vi.spyOn(Intl, 'NumberFormat').mockImplementation(function (...args) {
      return new Original(...args)
    })
    try {
      for (let i = 0; i < 50; i++) {
        expect(result.current('2.00')).toBe('$2.00')
        expect(result.current('0.0642')).toBe('$0.0642')
      }
      expect(formatter).toHaveBeenCalledTimes(2)
      expect(result.current(1.23456, { maxDecimals: 3 })).toBe('$1.235')
      expect(result.current(2.34567, { maxDecimals: 3 })).toBe('$2.346')
      expect(formatter).toHaveBeenCalledTimes(3)
    } finally {
      formatter.mockRestore()
    }
  })

  it('updates formatting when currency or locale changes', () => {
    const { result } = renderHook(() => ({
      format: useFormatCurrency(),
      update: useLocale().updateLocaleSettings,
    }), { wrapper })
    expect(result.current.format(12)).toBe('$12.00')
    act(() => result.current.update({ currency_code: 'EUR' }))
    expect(result.current.format(12)).toBe('€12.00')
    act(() => result.current.update({ locale: 'de-DE' }))
    expect(result.current.format(12)).toMatch(/12,00\s€/)
  })

  it('returns a function', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    expect(typeof result.current).toBe('function')
  })

  it('formats a number as USD by default', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    expect(result.current(1234.56)).toBe('$1,234.56')
  })

  it('returns empty string for null', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    expect(result.current(null)).toBe('')
  })

  it('returns empty string for undefined', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    expect(result.current(undefined)).toBe('')
  })

  it('returns empty string for NaN', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    expect(result.current(NaN)).toBe('')
  })

  it('formats zero as $0.00', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    expect(result.current(0)).toBe('$0.00')
  })

  it('handles string numbers', () => {
    const { result } = renderHook(() => useFormatCurrency(), { wrapper })
    // "100" coerces to number 100
    expect(result.current('100')).toBe('$100.00')
  })
})

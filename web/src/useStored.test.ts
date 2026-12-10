import { act, renderHook } from '@testing-library/react'
import { isChoice, isTripTimes } from './settings'
import { useStored } from './useStored'

const fallback = { morning: '08:00', evening: '16:00' }

describe('useStored', () => {
  afterEach(() => localStorage.clear())

  it('remembers a value over a reload', () => {
    const first = renderHook(() => useStored('trips', fallback, isTripTimes))
    act(() => first.result.current[1]({ morning: '07:30', evening: '16:00' }))
    first.unmount()

    const second = renderHook(() => useStored('trips', fallback, isTripTimes))

    expect(second.result.current[0].morning).toBe('07:30')
  })

  it('ignores a stored value that no longer fits', () => {
    localStorage.setItem('trips', '{"morning":"25:00"}')

    const { result } = renderHook(() => useStored('trips', fallback, isTripTimes))

    expect(result.current[0]).toEqual(fallback)
  })

  it('refuses a device or duration the API would not take', () => {
    expect(isChoice({ kind: 'activity', activity: 'sauna', minutes: 135 })).toBe(true)
    expect(isChoice({ kind: 'activity', activity: 'toaster' })).toBe(false)
    expect(isChoice({ kind: 'custom', minutes: 50, name: '' })).toBe(false)
  })
})

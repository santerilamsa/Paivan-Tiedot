import { act, renderHook } from '@testing-library/react'
import { useJson } from './useJson'

describe('useJson', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('retries soon after a failure', async () => {
    vi.useFakeTimers()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response('', { status: 502 }))
      .mockResolvedValueOnce(Response.json({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useJson<{ ok: boolean }>('/x', 300_000))
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(result.current.error).toBeDefined()

    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(result.current).toEqual({ data: { ok: true }, error: undefined })
  })
})

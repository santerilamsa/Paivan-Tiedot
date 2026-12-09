import { useEffect, useState } from 'react'
import { getJson } from './api'

interface State<T> {
  data: T | undefined
  error: Error | undefined
}

const RETRY_MS = 10_000

/**
 * Fetch `path` and refetch it every `refreshMs`. Keeps the previous data while a new
 * request is on its way, so the page does not flicker. After a failure it tries again
 * in 10 seconds instead of waiting for the next refresh. A null path fetches nothing.
 */
export function useJson<T>(path: string | null, refreshMs?: number): State<T> {
  const [state, setState] = useState<State<T>>({ data: undefined, error: undefined })
  const [tick, setTick] = useState(0)

  useEffect(() => {
    if (!refreshMs) return
    const id = setInterval(() => setTick((t) => t + 1), refreshMs)
    return () => clearInterval(id)
  }, [refreshMs])

  useEffect(() => {
    if (!state.error) return
    const id = setTimeout(() => setTick((t) => t + 1), RETRY_MS)
    return () => clearTimeout(id)
  }, [state.error])

  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    getJson<T>(path, controller.signal)
      .then((data) => setState({ data, error: undefined }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setState((s) => ({ ...s, error: error instanceof Error ? error : new Error(String(error)) }))
      })
    return () => controller.abort()
  }, [path, tick])

  return state
}

/** The current time, updated every `everyMs`. */
export function useNow(everyMs = 30_000): Date {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), everyMs)
    return () => clearInterval(id)
  }, [everyMs])
  return now
}

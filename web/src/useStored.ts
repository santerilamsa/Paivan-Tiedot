import { useEffect, useState } from 'react'

/**
 * `useState` that survives a reload. A stored value is used only if `isValid` accepts it,
 * so an old or hand-edited one cannot break the page. Storage may be unavailable (private
 * windows, blocked cookies); then this is plain state.
 */
export function useStored<T>(key: string, fallback: T, isValid: (value: unknown) => value is T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const stored: unknown = JSON.parse(localStorage.getItem(key) ?? 'null')
      return isValid(stored) ? stored : fallback
    } catch {
      return fallback
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // Not remembering is the only consequence.
    }
  }, [key, value])

  return [value, setValue] as const
}

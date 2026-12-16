import { useEffect } from 'react'
import { useStored } from './useStored'

export type Theme = 'light' | 'dark'

const PAGE_COLOR: Record<Theme, string> = { light: '#f2f5f7', dark: '#161a1f' }

/** `null` means the user has not picked, so the device's setting decides. */
function isPicked(value: unknown): value is Theme | null {
  return value === null || value === 'light' || value === 'dark'
}

function deviceTheme(): Theme {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function useTheme() {
  const [picked, setPicked] = useStored<Theme | null>('vartti.theme', null, isPicked)
  const theme = picked ?? deviceTheme()

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', PAGE_COLOR[theme])
  }, [theme])

  return [theme, () => setPicked(theme === 'dark' ? 'light' : 'dark')] as const
}

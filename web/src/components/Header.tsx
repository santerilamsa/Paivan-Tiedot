import { formatClock, formatDay } from '../format'
import { useTheme } from '../useTheme'

export function Header({ now }: { now: Date }) {
  const [theme, toggleTheme] = useTheme()

  return (
    <header className="header">
      <h1 className="wordmark">Päivän Tiedot</h1>
      <div className="header-side">
        <p className="header-meta">
          Oulu, <time dateTime={now.toISOString()}>{formatDay(now)} klo {formatClock(now)}</time>
        </p>
        <button type="button" className="theme-toggle" onClick={toggleTheme}>
          {theme === 'dark' ? 'Vaalea teema' : 'Tumma teema'}
        </button>
      </div>
    </header>
  )
}

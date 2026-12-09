import { formatClock, formatDay } from '../format'

export function Header({ now }: { now: Date }) {
  return (
    <header className="header">
      <h1 className="wordmark">Vartti</h1>
      <p className="header-meta">
        Oulu, <time dateTime={now.toISOString()}>{formatDay(now)} klo {formatClock(now)}</time>
      </p>
    </header>
  )
}

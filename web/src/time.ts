/** All display and day logic runs in Oulu's time zone, whatever the browser's own zone is. */
export const TIME_ZONE = 'Europe/Helsinki'

const datePart = new Intl.DateTimeFormat('sv-SE', {
  timeZone: TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})
const hourPart = new Intl.DateTimeFormat('en-GB', {
  timeZone: TIME_ZONE,
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

/** The local calendar date, as YYYY-MM-DD. */
export function localDate(at: Date): string {
  return datePart.format(at)
}

export function localHourMinute(at: Date): { hour: number; minute: number } {
  const [hour, minute] = hourPart.format(at).split(':').map(Number)
  return { hour, minute }
}

export function addDays(date: string, days: number): string {
  const [y, m, d] = date.split('-').map(Number)
  const shifted = new Date(Date.UTC(y, m - 1, d + days))
  return shifted.toISOString().slice(0, 10)
}

export type Deadline = 'today' | 'none' | 'day' | 'morning'

/**
 * The `window_end` to send for a deadline choice. "Morning" is the next 07:00 in Oulu.
 * A value without an offset is read by the backend as local time.
 */
export function deadlineEnd(deadline: Deadline, now: Date): string | undefined {
  switch (deadline) {
    case 'today':
      return `${addDays(localDate(now), 1)}T00:00:00`
    case 'none':
      return undefined
    case 'day': {
      // Rounded down to the quarter hour so the value, and the request, only change every 15 min.
      const quarter = 15 * 60_000
      const end = Math.floor(now.getTime() / quarter) * quarter + 24 * 3600_000
      return new Date(end).toISOString()
    }
    case 'morning': {
      const today = localDate(now)
      const date = localHourMinute(now).hour < 7 ? today : addDays(today, 1)
      return `${date}T07:00:00`
    }
  }
}

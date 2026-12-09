import { getPosition, getTimes } from 'suncalc'
import { addDays, localDate } from './time'

export const OULU = { latitude: 65.0121, longitude: 25.4651 }

export interface Interval {
  start: Date
  end: Date
}

/**
 * The dark hours between `from` and `to` in Oulu: everything outside sunrise to sunset.
 * Handles days when the sun never rises or never sets.
 */
export function nightsBetween(from: Date, to: Date, place = OULU): Interval[] {
  const days: Interval[] = []
  for (let date = addDays(localDate(from), -1); date <= localDate(to); date = addDays(date, 1)) {
    const noon = new Date(`${date}T10:00:00Z`) // about noon in Finland
    const times = getTimes(noon, place.latitude, place.longitude)
    const { sunrise, sunset } = times
    // Without a sunrise or sunset the sun stays up, or down, all day.
    if (!sunrise || !sunset || Number.isNaN(sunrise.getTime()) || Number.isNaN(sunset.getTime())) {
      const sunUp = getPosition(noon, place.latitude, place.longitude).altitude > 0
      if (sunUp) days.push({ start: new Date(`${date}T00:00:00Z`), end: new Date(`${addDays(date, 1)}T00:00:00Z`) })
      continue
    }
    days.push({ start: sunrise, end: sunset })
  }

  const nights: Interval[] = []
  let cursor = from.getTime()
  for (const day of days) {
    const start = Math.max(day.start.getTime(), from.getTime())
    const end = Math.min(day.end.getTime(), to.getTime())
    if (end <= start) continue
    if (start > cursor) nights.push({ start: new Date(cursor), end: new Date(start) })
    cursor = Math.max(cursor, end)
  }
  if (cursor < to.getTime()) nights.push({ start: new Date(cursor), end: to })
  return nights
}

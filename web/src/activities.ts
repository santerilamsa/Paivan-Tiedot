import type { Activity, Recommendation } from './api'

export const ACTIVITY_NAME: Record<Activity, string> = {
  laundry: 'Pyykit',
  sauna: 'Sauna',
  'ev-charging': 'Auton lataus',
}

export const ACTIVITIES = Object.keys(ACTIVITY_NAME) as Activity[]

/** "1 h", "1,5 h", "45 min" */
export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`
  const hours = minutes / 60
  return `${hours.toLocaleString('fi-FI', { maximumFractionDigits: 2 })} h`
}

/** Named after the answer itself, so a stale answer never carries the new choice's name. */
export function recommendationName(result: Recommendation): string {
  return result.activity ? ACTIVITY_NAME[result.activity] : formatDuration(result.duration_minutes)
}

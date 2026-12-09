import type { Activity, Choice, Recommendation } from './api'

/** Button order, and the name shown on the chart. */
export const ACTIVITY_NAME: Record<Activity, string> = {
  laundry: 'Pyykit',
  dishwasher: 'Astianpesukone',
  oven: 'Uuni',
  sauna: 'Sauna',
  'ev-charging': 'Auton lataus',
}

/** The same in the middle of a sentence: "Laita sauna päälle". */
const ACTIVITY_OBJECT: Record<Activity, string> = {
  laundry: 'pyykit',
  dishwasher: 'astianpesukone',
  oven: 'uuni',
  sauna: 'sauna',
  'ev-charging': 'auton lataus',
}

export const ACTIVITIES = Object.keys(ACTIVITY_NAME) as Activity[]

/** "1 h", "1,5 h", "45 min" */
export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`
  const hours = minutes / 60
  return `${hours.toLocaleString('fi-FI', { maximumFractionDigits: 2 })} h`
}

function customName(choice: Choice): string | null {
  return choice.kind === 'custom' && choice.name.trim() ? choice.name.trim() : null
}

/**
 * What the answer is for, as a label: the preset it answers, else the name the user gave
 * their own device, else just the duration. Presets come from the answer itself, so a
 * stale answer never carries the newly chosen preset's name.
 */
export function deviceLabel(result: Recommendation, choice: Choice): string {
  if (result.activity) return ACTIVITY_NAME[result.activity]
  const name = customName(choice)
  return name ? name.charAt(0).toUpperCase() + name.slice(1) : formatDuration(result.duration_minutes)
}

/** The device mid-sentence, or null when the user did not name it. */
export function deviceObject(result: Recommendation, choice: Choice): string | null {
  if (result.activity) return ACTIVITY_OBJECT[result.activity]
  const name = customName(choice)
  return name ? name.charAt(0).toLowerCase() + name.slice(1) : null
}

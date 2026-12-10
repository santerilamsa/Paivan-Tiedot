import { ACTIVITIES } from './activities'
import type { Choice } from './api'
import type { TripTimes } from './components/CyclingNow'
import type { Deadline } from './time'

function isDuration(value: unknown): value is number {
  return Number.isInteger(value) && (value as number) >= 15 && (value as number) <= 24 * 60 && (value as number) % 15 === 0
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function isChoice(value: unknown): value is Choice {
  if (!isRecord(value)) return false
  if (value.kind === 'custom') return isDuration(value.minutes) && typeof value.name === 'string'
  return (
    value.kind === 'activity' &&
    ACTIVITIES.some((a) => a === value.activity) &&
    (value.minutes === undefined || isDuration(value.minutes))
  )
}

export function isDeadline(value: unknown): value is Deadline {
  return value === 'today' || value === 'none' || value === 'day' || value === 'morning'
}

const CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/

export function isTripTimes(value: unknown): value is TripTimes {
  return (
    isRecord(value) &&
    [value.morning, value.evening].every((t) => typeof t === 'string' && CLOCK.test(t))
  )
}

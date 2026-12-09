import type { PriceLevel } from './api'
import { addDays, localDate, TIME_ZONE } from './time'

const cents = new Intl.NumberFormat('fi-FI', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const euros = new Intl.NumberFormat('fi-FI', { style: 'currency', currency: 'EUR' })
const degrees = new Intl.NumberFormat('fi-FI', { maximumFractionDigits: 0 })
const tenths = new Intl.NumberFormat('fi-FI', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const signedTenths = new Intl.NumberFormat('fi-FI', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
  signDisplay: 'exceptZero',
})
const percent = new Intl.NumberFormat('fi-FI', { maximumFractionDigits: 0 })
const clock = new Intl.DateTimeFormat('fi-FI', {
  timeZone: TIME_ZONE,
  hour: '2-digit',
  minute: '2-digit',
})
const dayAndDate = new Intl.DateTimeFormat('fi-FI', {
  timeZone: TIME_ZONE,
  weekday: 'short',
  day: 'numeric',
  month: 'numeric',
})

/** EUR/kWh from the API as cents, the unit Finns read prices in: 0.0853 -> "8,5". */
export function formatCents(eurPerKwh: number): string {
  return cents.format(eurPerKwh * 100)
}

export function formatEuros(value: number): string {
  return euros.format(value)
}

/** "−4 °C"; rounded to whole degrees, which is all a forecast can promise. */
export function formatTemperature(celsius: number): string {
  const rounded = Math.round(celsius)
  return `${degrees.format(rounded === 0 ? 0 : rounded)} °C` // never "−0 °C"
}

/** "−3,5 °C"; measured values to a tenth, as FMI gives them. */
export function formatMeasured(celsius: number): string {
  return `${tenths.format(celsius)} °C`
}

/** "+4,3°" or "−1,0°", for a difference from the normal. */
export function formatDifference(degrees: number): string {
  return `${signedTenths.format(degrees)}°`
}

/** How a month so far compares with the normal, as a short sentence. */
export function anomalyPhrase(anomaly: number): string {
  if (Math.abs(anomaly) < 0.5) return 'Lähes tavanomainen, alle puoli astetta normaalista.'
  const amount = tenths.format(Math.abs(anomaly))
  return `${amount} astetta tavanomaista ${anomaly > 0 ? 'lämpimämpi' : 'kylmempi'}.`
}

export function formatPercent(value: number): string {
  return `${percent.format(value)} %`
}

/** "02.30" */
export function formatClock(at: Date | string): string {
  return clock.format(new Date(at))
}

/** "ke 9.12." */
export function formatDay(at: Date | string): string {
  return dayAndDate.format(new Date(at))
}

/** "tänään", "huomenna" or a short weekday and date, relative to `now` in Oulu. */
export function relativeDay(at: Date | string, now: Date): string {
  const date = localDate(new Date(at))
  const today = localDate(now)
  if (date === today) return 'tänään'
  if (date === addDays(today, 1)) return 'huomenna'
  return formatDay(at)
}

export const LEVEL_LABEL: Record<PriceLevel, string> = {
  cheap: 'halpa',
  normal: 'tavallinen',
  expensive: 'kallis',
}

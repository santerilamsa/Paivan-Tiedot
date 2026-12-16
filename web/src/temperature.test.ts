import type { ForecastHour } from './api'
import { formatTemperature } from './format'
import { hourAt, temperatureRuns } from './temperature'

const hour = (time: string, temperature_c: number | null): ForecastHour => ({
  time,
  temperature_c,
  wind_speed_ms: 3,
  precipitation_mm: 0,
  feels_like_c: null,
  precipitation_type: null,
})

const forecast = [
  hour('2026-12-09T16:00:00Z', -2),
  hour('2026-12-09T17:00:00Z', -3),
  hour('2026-12-09T18:00:00Z', -4),
  hour('2026-12-09T19:00:00Z', null),
  hour('2026-12-09T20:00:00Z', -6),
  hour('2026-12-09T23:00:00Z', -9),
]

describe('temperatureRuns', () => {
  it('breaks the line where a value is missing', () => {
    const runs = temperatureRuns(forecast, new Date('2026-12-09T17:20:00Z'), new Date('2026-12-09T21:00:00Z'))

    expect(runs.map((run) => run.map((p) => p.celsius))).toEqual([[-3, -4], [-6]])
  })

  it('keeps one hour of margin so the line reaches the edges', () => {
    const runs = temperatureRuns(forecast, new Date('2026-12-09T17:20:00Z'), new Date('2026-12-09T18:30:00Z'))

    expect(runs[0][0].time).toEqual(new Date('2026-12-09T17:00:00Z'))
  })
})

describe('hourAt', () => {
  it('finds the forecast hour covering a moment', () => {
    expect(hourAt(forecast, new Date('2026-12-09T17:45:00Z'))?.temperature_c).toBe(-3)
    expect(hourAt(forecast, new Date('2026-12-09T21:15:00Z'))).toBeUndefined()
  })
})

describe('formatTemperature', () => {
  it('rounds to whole degrees with a real minus sign', () => {
    expect(formatTemperature(-4.38)).toBe('−4 °C')
    expect(formatTemperature(0.2)).toBe('0 °C')
    expect(formatTemperature(-0.2)).toBe('0 °C')
  })
})

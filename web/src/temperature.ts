import type { ForecastHour } from './api'

export interface TemperaturePoint {
  time: Date
  celsius: number
}

/**
 * The forecast as unbroken runs of known temperatures between `from` and `to`, with one
 * hour of margin on each side so the line reaches the chart's edges. A missing value
 * breaks the line instead of drawing a guess across it.
 */
export function temperatureRuns(hours: ForecastHour[], from: Date, to: Date): TemperaturePoint[][] {
  const margin = 3600_000
  const runs: TemperaturePoint[][] = []
  let run: TemperaturePoint[] = []
  for (const hour of hours) {
    const time = new Date(hour.time)
    if (time.getTime() < from.getTime() - margin || time.getTime() > to.getTime() + margin) continue
    if (hour.temperature_c === null) {
      if (run.length) runs.push(run)
      run = []
      continue
    }
    run.push({ time, celsius: hour.temperature_c })
  }
  if (run.length) runs.push(run)
  return runs
}

/** The forecast hour that covers `at`, if there is one. */
export function hourAt(hours: ForecastHour[], at: Date): ForecastHour | undefined {
  return hours.find((h) => {
    const start = new Date(h.time).getTime()
    return start <= at.getTime() && at.getTime() < start + 3600_000
  })
}

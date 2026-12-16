import type { ForecastHour, PrecipitationType } from './api'

const millimetres = new Intl.NumberFormat('fi-FI', { minimumFractionDigits: 1, maximumFractionDigits: 1 })

/** A kind of precipitation as it reads before an amount; "unknown" when FMI does not say. */
export const AMOUNT_WORD: Record<PrecipitationType | 'unknown', string> = {
  rain: 'vesisadetta',
  sleet: 'räntää',
  snow: 'lumisadetta',
  freezing: 'jäätävää sadetta',
  unknown: 'sadetta',
}

/** "lumisadetta 0,3 mm"; millimetres are of water, also for snow. */
export function amountPhrase(type: PrecipitationType | null, mm: number): string {
  return `${AMOUNT_WORD[type ?? 'unknown']} ${millimetres.format(mm)} mm`
}

/** Enough to show as at least 0,1 mm. */
export function isWet(hour: ForecastHour | undefined): hour is ForecastHour & { precipitation_mm: number } {
  return (hour?.precipitation_mm ?? 0) >= 0.05
}

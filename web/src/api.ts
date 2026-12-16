export type PriceLevel = 'cheap' | 'normal' | 'expensive'

export type Activity = 'laundry' | 'dishwasher' | 'oven' | 'sauna' | 'ev-charging'

/** One 15-minute slot. Times are ISO strings with a Helsinki offset, prices EUR/kWh. */
export interface PriceSlot {
  start: string
  end: string
  price_with_tax: number
  price_no_tax: number
  level: PriceLevel
}

export interface UpcomingPrices {
  area: string
  unit: string
  slots: PriceSlot[]
}

export interface ForecastHour {
  time: string
  temperature_c: number | null
  wind_speed_ms: number | null
  precipitation_mm: number | null
  feels_like_c: number | null
  /** What any precipitation in this hour would be; also set for dry hours. */
  precipitation_type: PrecipitationType | null
}

export type PrecipitationType = 'rain' | 'sleet' | 'snow' | 'freezing'

export type Outfit = 'summer' | 'light' | 'midseason' | 'winter' | 'warm_winter' | 'arctic'

export type ClothingExtra = 'windproof' | 'rainwear' | 'waterproof_shoes' | 'grip'

/** What to wear in the daytime of `date` (YYYY-MM-DD). `outfit` and the temperatures are
 * null when the forecast does not reach the day. */
export interface Clothing {
  date: string
  outfit: Outfit | null
  extras: ClothingExtra[]
  feels_like_min_c: number | null
  feels_like_max_c: number | null
}

export interface WeatherForecast {
  place: string
  hours: ForecastHour[]
}

/** One observed day; `date` is YYYY-MM-DD, temperatures °C to a tenth. */
export interface HistoryDay {
  date: string
  mean_c: number
  normal_c: number
  anomaly_c: number
}

/** This month so far against the normal; the averages are null before the first observed day. */
export interface WeatherHistory {
  station: string
  normal_period: string
  month: string
  days_in_month: number
  mean_c: number | null
  normal_c: number | null
  anomaly_c: number | null
  days: HistoryDay[]
}

export type RoadLevel = 'normal' | 'caution' | 'slippery'

export type RoadReason =
  | 'ice'
  | 'snow'
  | 'slush'
  | 'frost'
  | 'very_low_friction'
  | 'low_friction'
  | 'wet_near_freezing'
  | 'frost_forming'
  | 'station_warning'
  | 'forecast_poor'
  | 'forecast_very_poor'
  | 'forecast_slippery'

export type RoadSurface =
  | 'sensor_fault'
  | 'dry'
  | 'moist'
  | 'wet'
  | 'wet_salted'
  | 'frost'
  | 'snow'
  | 'ice'
  | 'moist_salted'
  | 'slush'

/** Why the level is what it is; `at` is set when a forecast expects it, null for now. */
export interface RoadFinding {
  reason: RoadReason
  level: RoadLevel
  at: string | null
}

export interface RoadConditions {
  station: string
  section: string
  level: RoadLevel
  findings: RoadFinding[]
  observation: {
    measured_at: string
    air_c: number | null
    road_c: number | null
    friction: number | null
    surface: RoadSurface | null
    /** False when the station has been silent for an hour; then it is not assessed. */
    current: boolean
  } | null
  forecast: { time: string; level: RoadLevel; road_c: number | null; air_c: number | null; road_surface: string | null }[]
}

export interface PriceWindow {
  start: string
  end: string
  average_price: number
  reference_average: number
  savings_percent: number | null
  start_now_average: number | null
  savings_vs_now_percent: number | null
  estimated_cost_eur: number | null
  start_now_cost_eur: number | null
  savings_vs_now_eur: number | null
}

export interface ChosenRun {
  start: string
  end: string
  average_price: number
  estimated_cost_eur: number | null
  extra_vs_cheapest_eur: number | null
}

export interface Recommendation {
  activity: Activity | null
  duration_minutes: number
  window_end: string | null
  power_kw: number | null
  unit: string
  window: PriceWindow | null
  chosen: ChosenRun | null
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api${path}`, { signal, headers: { Accept: 'application/json' } })
  if (!response.ok) {
    throw new ApiError(response.status, `${path} vastasi ${response.status}`)
  }
  return (await response.json()) as T
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

/** A preset, or the user's own device: `name` is only for display and is never sent. */
export type Choice =
  | { kind: 'activity'; activity: Activity; minutes?: number }
  | { kind: 'custom'; minutes: number; name: string }

export function recommendationPath(choice: Choice, windowEnd?: string, startAt?: string): string {
  const shared = { window_end: windowEnd, start_at: startAt }
  if (choice.kind === 'activity') {
    return `/recommendations/${choice.activity}${query({ duration_minutes: choice.minutes, ...shared })}`
  }
  return `/recommendations/window${query({ duration_minutes: choice.minutes, ...shared })}`
}

export type TravelMode = 'driving' | 'cycling' | 'walking'

export type TravelConcern = 'slippery' | 'cold' | 'wind' | 'rain'

export interface Trip {
  name: 'morning' | 'evening'
  at: string
  /** Null when the weather forecast does not reach the trip. */
  level: RoadLevel | null
  reasons: { concern: TravelConcern; level: RoadLevel }[]
  road_known: boolean
  temperature_c: number | null
  wind_speed_ms: number | null
  precipitation_mm: number | null
  precipitation_type: PrecipitationType | null
}

export interface Trips {
  trips: Trip[]
}

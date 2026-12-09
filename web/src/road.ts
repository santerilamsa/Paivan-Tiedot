import type { RoadConditions, RoadFinding, RoadLevel, RoadSurface } from './api'
import { formatClock, formatMeasured } from './format'

export const ROAD_LEVEL_TITLE: Record<RoadLevel, string> = {
  normal: 'Normaali keli',
  caution: 'Varo liukkautta',
  slippery: 'Liukas keli',
}

const SURFACE: Record<RoadSurface, string | null> = {
  sensor_fault: null,
  dry: 'kuiva',
  moist: 'kostea',
  wet: 'märkä',
  wet_salted: 'märkä ja suolattu',
  frost: 'kuurainen',
  snow: 'luminen',
  ice: 'jäinen',
  moist_salted: 'kostea ja suolattu',
  slush: 'sohjoinen',
}

const friction = new Intl.NumberFormat('fi-FI', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** One plain sentence per finding; forecast findings say when. */
export function findingText(finding: RoadFinding): string {
  const at = finding.at ? formatClock(finding.at) : ''
  switch (finding.reason) {
    case 'ice':
      return 'Tiellä on jäätä.'
    case 'snow':
      return 'Tiellä on lunta.'
    case 'slush':
      return 'Tiellä on sohjoa.'
    case 'frost':
      return 'Tiellä on kuuraa.'
    case 'very_low_friction':
      return 'Pito on hyvin heikko.'
    case 'low_friction':
      return 'Pito on tavallista heikompi.'
    case 'wet_near_freezing':
      return 'Märkä tie on nollan tuntumassa ja voi jäätyä.'
    case 'frost_forming':
      return 'Tienpintaan muodostuu kuuraa.'
    case 'station_warning':
      return 'Tiesääasema varoittaa liukkaudesta.'
    case 'forecast_poor':
      return `Keli heikkenee klo ${at} mennessä.`
    case 'forecast_very_poor':
      return `Keli on erittäin huono klo ${at} mennessä.`
    case 'forecast_slippery':
      return `Liukkautta odotetaan klo ${at} mennessä.`
  }
}

/** "Tienpinta −4,5 °C, kostea, pito 0,82." from whatever the station measures. */
export function readingText(observation: NonNullable<RoadConditions['observation']>): string | null {
  const parts: string[] = []
  if (observation.road_c !== null) parts.push(`Tienpinta ${formatMeasured(observation.road_c)}`)
  const surface = observation.surface && SURFACE[observation.surface]
  if (surface) parts.push(parts.length ? surface : surface.charAt(0).toUpperCase() + surface.slice(1))
  if (observation.friction !== null) parts.push(`pito ${friction.format(observation.friction)}`)
  return parts.length ? `${parts.join(', ')}.` : null
}

/** The level from what the station measures now, before any forecast. */
export function levelNow(conditions: RoadConditions): RoadLevel {
  const now = conditions.findings.filter((f) => f.at === null).map((f) => f.level)
  if (now.includes('slippery')) return 'slippery'
  if (now.includes('caution')) return 'caution'
  return 'normal'
}

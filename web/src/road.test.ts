import type { RoadConditions } from './api'
import { findingText, levelNow, readingText } from './road'

const observation: NonNullable<RoadConditions['observation']> = {
  measured_at: '2026-12-09T21:21:38+02:00',
  air_c: -5.4,
  road_c: -4.5,
  friction: 0.82,
  surface: 'moist',
  current: true,
}

describe('road conditions in words', () => {
  it('reads out what the station measures', () => {
    expect(readingText(observation)).toBe('Tienpinta −4,5 °C, kostea, pito 0,82.')
    expect(readingText({ ...observation, road_c: null, friction: null })).toBe('Kostea.')
    expect(readingText({ ...observation, road_c: null, friction: null, surface: 'sensor_fault' })).toBeNull()
  })

  it('says when a forecast expects trouble', () => {
    expect(findingText({ reason: 'forecast_poor', level: 'caution', at: '2026-12-10T04:00:00+02:00' })).toBe(
      'Keli heikkenee klo 04.00 mennessä.',
    )
    expect(findingText({ reason: 'ice', level: 'slippery', at: null })).toBe('Tiellä on jäätä.')
  })

  it('separates the level now from the forecast', () => {
    const conditions = {
      level: 'slippery',
      findings: [
        { reason: 'frost_forming', level: 'caution', at: null },
        { reason: 'forecast_very_poor', level: 'slippery', at: '2026-12-10T04:00:00+02:00' },
      ],
    } as RoadConditions

    expect(levelNow(conditions)).toBe('caution')
  })
})

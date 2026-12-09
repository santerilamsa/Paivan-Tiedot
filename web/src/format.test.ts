import { formatDuration } from './activities'
import { anomalyPhrase, formatCents, formatClock, formatDifference, formatMeasured, relativeDay } from './format'

describe('formatting for Finnish readers', () => {
  it('shows EUR/kWh as cents with a decimal comma', () => {
    expect(formatCents(0.08503)).toBe('8,5')
    expect(formatCents(0.1)).toBe('10,0')
  })

  it('shows negative prices with a minus sign', () => {
    expect(formatCents(-0.0031)).toMatch(/^[−-]0,3$/)
  })

  it('shows clock times in Oulu time with a dot', () => {
    expect(formatClock('2026-12-10T00:30:00Z')).toBe('02.30')
  })

  it('names today and tomorrow', () => {
    const now = new Date('2026-12-09T17:00:00Z')
    expect(relativeDay('2026-12-09T20:00:00Z', now)).toBe('tänään')
    expect(relativeDay('2026-12-10T00:30:00Z', now)).toBe('huomenna')
  })

  it('writes durations in hours or minutes', () => {
    expect(formatDuration(45)).toBe('45 min')
    expect(formatDuration(60)).toBe('1 h')
    expect(formatDuration(90)).toBe('1,5 h')
  })

  it('says how the month so far compares with the normal', () => {
    expect(anomalyPhrase(4.5)).toBe('4,5 astetta tavanomaista lämpimämpi.')
    expect(anomalyPhrase(-1)).toBe('1,0 astetta tavanomaista kylmempi.')
    expect(anomalyPhrase(0.4)).toBe('Lähes tavanomainen, alle puoli astetta normaalista.')
  })

  it('shows measured temperatures and differences to a tenth', () => {
    expect(formatMeasured(-3.5)).toBe('−3,5 °C')
    expect(formatDifference(4.3)).toBe('+4,3°')
    expect(formatDifference(-1)).toBe('−1,0°')
  })
})

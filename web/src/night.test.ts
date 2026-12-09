import { nightsBetween } from './night'

const hours = (ms: number) => ms / 3600_000

describe('nightsBetween in Oulu', () => {
  it('leaves only a few hours of daylight in December', () => {
    const from = new Date('2026-12-09T22:00:00Z') // 10.12. 00:00 in Finland
    const to = new Date('2026-12-10T22:00:00Z')

    const nights = nightsBetween(from, to)
    const dark = nights.reduce((sum, n) => sum + (n.end.getTime() - n.start.getTime()), 0)

    expect(nights).toHaveLength(2)
    expect(nights[0].start).toEqual(from)
    expect(nights[1].end).toEqual(to)
    expect(hours(dark)).toBeGreaterThan(20)
    expect(hours(dark)).toBeLessThan(21.5)
  })

  it('has only a short dip below the horizon at midsummer', () => {
    const from = new Date('2026-06-20T21:00:00Z')
    const to = new Date('2026-06-21T21:00:00Z')

    const nights = nightsBetween(from, to)

    expect(nights).toHaveLength(1)
    expect(hours(nights[0].end.getTime() - nights[0].start.getTime())).toBeLessThan(2)
  })
})

describe('nightsBetween beyond the Arctic Circle', () => {
  const utsjoki = { latitude: 69.9077, longitude: 27.0266 }

  it('has no night when the sun never sets', () => {
    const from = new Date('2026-06-20T21:00:00Z')
    const to = new Date('2026-06-21T21:00:00Z')

    expect(nightsBetween(from, to, utsjoki)).toEqual([])
  })

  it('is all night when the sun never rises', () => {
    const from = new Date('2026-12-20T22:00:00Z')
    const to = new Date('2026-12-21T22:00:00Z')

    expect(nightsBetween(from, to, utsjoki)).toEqual([{ start: from, end: to }])
  })
})

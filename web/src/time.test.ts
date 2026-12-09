import { addDays, deadlineEnd, localDate } from './time'

describe('localDate', () => {
  it('uses Oulu time, not UTC', () => {
    // 23:30 UTC on 8 December is already 01:30 on 9 December in Finland.
    expect(localDate(new Date('2026-12-08T23:30:00Z'))).toBe('2026-12-09')
  })
})

describe('addDays', () => {
  it('rolls over months and years', () => {
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28')
  })
})

describe('deadlineEnd', () => {
  it('sends no deadline for "ei rajaa"', () => {
    expect(deadlineEnd('none', new Date())).toBeUndefined()
  })

  it('aims for tomorrow 07:00 in the evening', () => {
    expect(deadlineEnd('morning', new Date('2026-12-09T17:30:00Z'))).toBe('2026-12-10T07:00:00')
  })

  it('aims for this morning 07:00 when it is still night', () => {
    // 02:00 in Finland
    expect(deadlineEnd('morning', new Date('2026-12-09T00:00:00Z'))).toBe('2026-12-09T07:00:00')
  })

  it('rounds a day ahead down to the quarter hour', () => {
    expect(deadlineEnd('day', new Date('2026-12-09T17:38:12Z'))).toBe('2026-12-10T17:30:00.000Z')
  })
})

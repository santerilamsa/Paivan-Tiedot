import type { Recommendation } from './api'
import { deviceLabel, deviceObject } from './activities'

const answer = (activity: Recommendation['activity'], minutes = 90) =>
  ({ activity, duration_minutes: minutes }) as Recommendation

describe('device names', () => {
  it('uses the preset the answer is for', () => {
    // Even if the user has already picked something else, the label matches the answer.
    const choice = { kind: 'custom', minutes: 90, name: 'uuni' } as const
    expect(deviceLabel(answer('dishwasher'), choice)).toBe('Astianpesukone')
    expect(deviceObject(answer('ev-charging'), choice)).toBe('auton lataus')
  })

  it('uses the name the user gave their own device', () => {
    const choice = { kind: 'custom', minutes: 90, name: ' kuivausrumpu ' } as const
    expect(deviceLabel(answer(null), choice)).toBe('Kuivausrumpu')
    expect(deviceObject(answer(null), choice)).toBe('kuivausrumpu')
  })

  it('falls back to the duration without a name', () => {
    const choice = { kind: 'custom', minutes: 90, name: '' } as const
    expect(deviceLabel(answer(null), choice)).toBe('1,5 h')
    expect(deviceObject(answer(null), choice)).toBeNull()
  })
})

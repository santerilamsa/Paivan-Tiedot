import { fireEvent, render, screen } from '@testing-library/react'
import type { Cycling } from '../api'
import { CyclingNow } from './CyclingNow'

const now = new Date('2026-12-09T04:00:00Z')
const times = { morning: '08:00', evening: '16:00' }

const cycling: Cycling = {
  trips: [
    {
      name: 'morning',
      at: '2026-12-09T08:00:00+02:00',
      level: 'slippery',
      reasons: [
        { concern: 'slippery', level: 'slippery' },
        { concern: 'cold', level: 'caution' },
      ],
      road_known: true,
      temperature_c: -12,
      wind_speed_ms: 2,
      precipitation_mm: 0,
    },
    {
      name: 'evening',
      at: '2026-12-09T16:00:00+02:00',
      level: 'normal',
      reasons: [],
      road_known: false,
      temperature_c: -3,
      wind_speed_ms: 3,
      precipitation_mm: 0,
    },
  ],
}

describe('CyclingNow', () => {
  it('gives a verdict and the reasons for both trips', () => {
    render(<CyclingNow now={now} cycling={cycling} failed={false} times={times} onTimes={vi.fn()} />)

    expect(screen.getByText('Ei kannata')).toBeInTheDocument()
    expect(screen.getByText('On liukasta ja on kylmä.')).toBeInTheDocument()
    expect(screen.getByText('Sää on hyvä')).toBeInTheDocument()
    expect(screen.getByText(/Liukkaudesta ei ole vielä tietoa/)).toBeInTheDocument()
  })

  it('lets the user move a trip', () => {
    const onTimes = vi.fn()
    render(<CyclingNow now={now} cycling={cycling} failed={false} times={times} onTimes={onTimes} />)

    fireEvent.change(screen.getByLabelText('Menomatka'), { target: { value: '07:30' } })

    expect(onTimes).toHaveBeenCalledWith({ morning: '07:30', evening: '16:00' })
  })
})

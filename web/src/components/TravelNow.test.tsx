import { fireEvent, render, screen, within } from '@testing-library/react'
import type { Trip, Trips } from '../api'
import { TravelNow } from './TravelNow'

const now = new Date('2026-12-09T04:00:00Z')
const times = { morning: '08:00', evening: '16:00' }

const morning: Trip = {
  name: 'morning',
  at: '2026-12-09T08:00:00+02:00',
  level: 'normal',
  reasons: [],
  road_known: true,
  temperature_c: -12,
  wind_speed_ms: 2,
  precipitation_mm: 0,
  precipitation_type: 'snow',
}
const evening: Trip = { ...morning, name: 'evening', at: '2026-12-09T16:00:00+02:00', road_known: false }

const driving: Trips = { trips: [morning, evening] }
const cycling: Trips = {
  trips: [
    {
      ...morning,
      level: 'slippery',
      reasons: [
        { concern: 'slippery', level: 'slippery' },
        { concern: 'cold', level: 'caution' },
      ],
    },
    { ...evening, level: null },
  ],
}
const travel = { driving, cycling, walking: driving }

describe('TravelNow', () => {
  it('compares the modes, with reasons only where there is something to say', () => {
    render(<TravelNow now={now} travel={travel} failed={false} times={times} onTimes={vi.fn()} />)

    const car = screen.getByRole('row', { name: /Autolla/ })
    expect(within(car).getAllByText('Hyvä')).toHaveLength(2)
    const bike = screen.getByRole('row', { name: /Pyörällä/ })
    expect(within(bike).getByText('Huono')).toBeInTheDocument()
    expect(within(bike).getByText('On liukasta ja on kylmä')).toBeInTheDocument()
    expect(within(bike).getByText('Ei vielä ennustetta')).toBeInTheDocument()
  })

  it('names what is falling', () => {
    const rainy: Trips = { trips: [{ ...morning, level: 'caution', reasons: [{ concern: 'rain', level: 'caution' }] }] }
    render(
      <TravelNow now={now} travel={{ ...travel, cycling: rainy }} failed={false} times={times} onTimes={vi.fn()} />,
    )

    expect(screen.getByText('Sataa vähän lunta')).toBeInTheDocument()
  })

  it('tells the weather and the missing road forecast once per trip', () => {
    render(<TravelNow now={now} travel={travel} failed={false} times={times} onTimes={vi.fn()} />)

    expect(screen.getByText(/klo 08\.00, −12 °C, tuuli 2 m\/s/)).toBeInTheDocument()
    expect(screen.getAllByText('Liukkaudesta ei ole vielä tietoa.')).toHaveLength(1)
  })

  it('says when a mode could not be fetched', () => {
    render(
      <TravelNow
        now={now}
        travel={{ ...travel, walking: undefined }}
        failed
        times={times}
        onTimes={vi.fn()}
      />,
    )

    expect(screen.getByText(/Matka-arviota ei saatu haettua/)).toBeInTheDocument()
  })

  it('lets the user move a trip', () => {
    const onTimes = vi.fn()
    render(<TravelNow now={now} travel={travel} failed={false} times={times} onTimes={onTimes} />)

    fireEvent.change(screen.getByLabelText('Menomatka'), { target: { value: '07:30' } })

    expect(onTimes).toHaveBeenCalledWith({ morning: '07:30', evening: '16:00' })
  })
})

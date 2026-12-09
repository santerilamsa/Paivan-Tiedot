import { render, screen } from '@testing-library/react'
import type { PriceSlot, Recommendation } from '../api'
import { NowPrice } from './NowPrice'

const now = new Date('2026-12-09T17:20:00Z') // 19.20 in Oulu

const slots: PriceSlot[] = [
  { start: '2026-12-09T19:15:00+02:00', end: '2026-12-09T19:30:00+02:00', price_with_tax: 0.0812, price_no_tax: 0.0647, level: 'expensive' },
  { start: '2026-12-10T02:30:00+02:00', end: '2026-12-10T02:45:00+02:00', price_with_tax: 0.031, price_no_tax: 0.0247, level: 'cheap' },
]

const cheapestHour = {
  window: { start: '2026-12-10T02:30:00+02:00', end: '2026-12-10T03:30:00+02:00' },
} as Recommendation

describe('NowPrice', () => {
  it('shows the running slot in cents with its level', () => {
    render(<NowPrice now={now} slots={slots} cheapestHour={cheapestHour} failed={false} />)

    expect(screen.getByText('8,1')).toBeInTheDocument()
    expect(screen.getByText('kallis')).toBeInTheDocument()
    expect(screen.getByText(/Tulevat vartit 3,1–8,1 snt\/kWh/)).toBeInTheDocument()
    expect(screen.getByText(/Halvin tunti alkaa huomenna klo\s02\.30/)).toBeInTheDocument()
  })

  it('says what to do when prices could not be fetched', () => {
    render(<NowPrice now={now} slots={undefined} cheapestHour={undefined} failed />)

    expect(screen.getByText(/Tarkista, että palvelin on käynnissä/)).toBeInTheDocument()
  })
})

import { render, screen } from '@testing-library/react'
import type { WeatherHistory } from '../api'
import { MonthWeather } from './MonthWeather'

const december: WeatherHistory = {
  station: 'Oulun lentoasema',
  normal_period: '1991–2020',
  month: '2026-12-01',
  days_in_month: 31,
  mean_c: 0.6,
  normal_c: -3.9,
  anomaly_c: 4.5,
  days: [
    { date: '2026-12-01', mean_c: 0.8, normal_c: -3.5, anomaly_c: 4.3 },
    { date: '2026-12-08', mean_c: -1.8, normal_c: -4.3, anomaly_c: 2.5 },
  ],
}

describe('MonthWeather', () => {
  it('compares the month so far with the normal', () => {
    render(<MonthWeather history={december} failed={false} />)

    expect(screen.getByRole('heading', { name: 'Joulukuu tähän asti' })).toBeInTheDocument()
    expect(screen.getByText('4,5 astetta tavanomaista lämpimämpi.')).toBeInTheDocument()
    expect(screen.getByText('Keskilämpö 0,6 °C, normaali näille päiville −3,9 °C.')).toBeInTheDocument()
    expect(screen.getByText('Oulun lentoasema, vertailukausi 1991–2020.')).toBeInTheDocument()
  })

  it('waits for the first measured day of a new month', () => {
    const january = { ...december, month: '2027-01-01', mean_c: null, normal_c: null, anomaly_c: null, days: [] }

    render(<MonthWeather history={january} failed={false} />)

    expect(screen.getByRole('heading', { name: 'Tammikuu tähän asti' })).toBeInTheDocument()
    expect(screen.getByText(/Vertailu alkaa, kun kuun ensimmäisen päivän keskilämpö on mitattu/)).toBeInTheDocument()
  })

  it('says what to do when the history could not be fetched', () => {
    render(<MonthWeather history={undefined} failed />)

    expect(screen.getByText(/Tarkista, että palvelin on käynnissä/)).toBeInTheDocument()
  })
})

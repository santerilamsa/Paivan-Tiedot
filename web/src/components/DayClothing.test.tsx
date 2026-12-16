import { render, screen, within } from '@testing-library/react'
import type { Clothing, ForecastHour } from '../api'
import { DayClothing } from './DayClothing'

const now = new Date('2026-12-09T04:00:00Z') // 06.00 in Oulu

const clothing: Clothing = {
  date: '2026-12-09',
  outfit: 'winter',
  extras: ['waterproof_shoes'],
  feels_like_min_c: -5.4,
  feels_like_max_c: -4,
}

const hour = (time: string, mm: number, type: ForecastHour['precipitation_type'] = 'snow'): ForecastHour => ({
  time: `2026-12-09T${time}:00+02:00`,
  temperature_c: -1,
  wind_speed_ms: 3,
  precipitation_mm: mm,
  feels_like_c: -5,
  precipitation_type: type,
})

const forecast = [hour('06:00', 9), hour('07:00', 0), hour('08:00', 1.2), hour('09:00', 0.4, 'sleet'), hour('21:00', 9)]

describe('DayClothing', () => {
  it('says what to wear and what falls during the daytime', () => {
    render(<DayClothing now={now} clothing={clothing} forecast={forecast} failed={false} />)

    expect(screen.getByRole('heading', { name: 'Mitä päälle tänään?' })).toBeInTheDocument()
    expect(screen.getByText('Talvitakki, pipo ja hanskat')).toBeInTheDocument()
    expect(screen.getByText(/klo 7–21\. Lumisadetta 1,2 mm, räntää 0,4 mm\./)).toBeInTheDocument()
    expect(within(screen.getByRole('list', { name: 'Lisäksi' })).getByText('Vedenpitävät kengät')).toBeInTheDocument()
    const hours = within(screen.getByRole('list', { name: 'Sää tunneittain' })).getAllByRole('listitem')
    expect(hours.map((h) => h.textContent)).toEqual(['07−5°', '08−5°lumisadetta 1,2 mm', '09−5°räntää 0,4 mm'])
  })

  it('speaks of tomorrow once the day is over, and of dry weather', () => {
    const evening = new Date('2026-12-08T20:00:00Z')
    render(<DayClothing now={evening} clothing={clothing} forecast={[hour('07:00', 0)]} failed={false} />)

    expect(screen.getByRole('heading', { name: 'Mitä päälle huomenna?' })).toBeInTheDocument()
    expect(screen.getByText(/Poutaa\./)).toBeInTheDocument()
    expect(screen.queryByText('lumi')).not.toBeInTheDocument()
  })

  it('says when the forecast does not reach the day', () => {
    const empty = { ...clothing, outfit: null, extras: [], feels_like_min_c: null, feels_like_max_c: null }
    render(<DayClothing now={now} clothing={empty} forecast={[]} failed={false} />)

    expect(screen.getByText('Ennuste ei vielä ulotu tälle päivälle.')).toBeInTheDocument()
  })
})

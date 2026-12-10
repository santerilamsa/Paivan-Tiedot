import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentProps } from 'react'
import type { Recommendation } from '../api'
import { Planner } from './Planner'

const now = new Date('2026-12-09T17:20:00Z')

const sauna: Recommendation = {
  activity: 'sauna',
  duration_minutes: 120,
  window_end: null,
  power_kw: 6,
  unit: 'EUR/kWh',
  chosen: null,
  window: {
    start: '2026-12-10T02:30:00+02:00',
    end: '2026-12-10T04:30:00+02:00',
    average_price: 0.03716,
    reference_average: 0.059,
    savings_percent: 37,
    start_now_average: 0.0524,
    savings_vs_now_percent: 29.1,
    estimated_cost_eur: 0.45,
    start_now_cost_eur: 0.63,
    savings_vs_now_eur: 0.18,
  },
}

function renderPlanner(overrides: Partial<ComponentProps<typeof Planner>> = {}) {
  const props: ComponentProps<typeof Planner> = {
    now,
    choice: { kind: 'activity', activity: 'sauna' },
    onChoice: vi.fn(),
    deadline: 'none',
    onDeadline: vi.fn(),
    presetMinutes: { laundry: 60, dishwasher: 120, oven: 60, sauna: 120, 'ev-charging': 240 },
    result: sauna,
    failed: false,
    startAt: undefined,
    startOptions: [],
    onStartAt: vi.fn(),
    ...overrides,
  }
  render(<Planner {...props} />)
  return props
}

describe('Planner', () => {
  it('tells when to start and how much it saves', () => {
    renderPlanner()

    expect(screen.getByText(/Laita sauna päälle huomenna klo\s02\.30, valmis klo\s04\.30/)).toBeInTheDocument()
    expect(screen.getByText(/Säästät noin 0,18\s€ \(29 %\)/)).toBeInTheDocument()
  })

  it('shows durations the backend uses on the presets', () => {
    renderPlanner()

    expect(screen.getByRole('button', { name: /Sauna 2 h/ })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: /Auton lataus 4 h/ })).toHaveAttribute('aria-pressed', 'false')
  })

  it('switches activity and deadline', async () => {
    const props = renderPlanner()

    await userEvent.click(screen.getByRole('button', { name: /Pyykit/ }))
    await userEvent.click(screen.getByLabelText('huomisaamuna klo 7'))

    expect(props.onChoice).toHaveBeenCalledWith({ kind: 'activity', activity: 'laundry' })
    expect(props.onDeadline).toHaveBeenCalledWith('morning')
  })

  it('only sends custom durations in whole quarters', async () => {
    const props = renderPlanner({ choice: { kind: 'custom', minutes: 90, name: '' } })
    const input = screen.getByLabelText('Kesto minuutteina')

    await userEvent.clear(input)
    await userEvent.type(input, '50')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(props.onChoice).not.toHaveBeenCalledWith(expect.objectContaining({ minutes: 50 }))

    await userEvent.clear(input)
    await userEvent.type(input, '45')
    expect(props.onChoice).toHaveBeenLastCalledWith({ kind: 'custom', minutes: 45, name: '' })
  })

  it("names the user's own device in the answer", async () => {
    const custom = { ...sauna, activity: null, duration_minutes: 90 }
    const props = renderPlanner({ choice: { kind: 'custom', minutes: 90, name: 'Kuivausrumpu' }, result: custom })

    expect(screen.getByText(/Laita kuivausrumpu päälle huomenna/)).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Mikä laite?'), 'x')
    expect(props.onChoice).toHaveBeenLastCalledWith({ kind: 'custom', minutes: 90, name: 'Kuivausrumpux' })
  })

  it('falls back to a plain start when the device has no name', () => {
    renderPlanner({
      choice: { kind: 'custom', minutes: 90, name: ' ' },
      result: { ...sauna, activity: null, duration_minutes: 90 },
    })

    expect(screen.getByText(/^Aloita huomenna klo/)).toBeInTheDocument()
  })

  it('explains a missing window instead of showing nothing', () => {
    renderPlanner({ result: { ...sauna, window: null } })

    expect(screen.getByText(/Huomisen hinnat julkaistaan noin klo 14/)).toBeInTheDocument()
  })

  it('lets the user change how long the preset runs', async () => {
    const props = renderPlanner()

    await userEvent.click(screen.getByRole('button', { name: 'Pidennä 15 minuuttia' }))

    expect(props.onChoice).toHaveBeenCalledWith({ kind: 'activity', activity: 'sauna', minutes: 135 })
  })

  it('prices the start time the user picked', async () => {
    const start = '2026-12-09T20:00:00+02:00'
    const chosen = {
      start,
      end: '2026-12-09T22:00:00+02:00',
      average_price: 0.05,
      estimated_cost_eur: 0.6,
      extra_vs_cheapest_eur: 0.15,
    }
    const props = renderPlanner({ startAt: start, startOptions: [start], result: { ...sauna, chosen } })

    expect(screen.getByText(/maksaa noin 0,60\s€.*0,15\s€ kalliimpi/)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Oma aloitusaika'), '')
    expect(props.onStartAt).toHaveBeenCalledWith(undefined)
  })
})

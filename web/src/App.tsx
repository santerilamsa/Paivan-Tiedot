import { useState } from 'react'
import type {
  Activity,
  Choice,
  Recommendation,
  RoadConditions,
  UpcomingPrices,
  WeatherForecast,
  WeatherHistory,
} from './api'
import { recommendationPath } from './api'
import { deviceLabel } from './activities'
import { Header } from './components/Header'
import { MonthWeather } from './components/MonthWeather'
import { NowPrice } from './components/NowPrice'
import { Planner } from './components/Planner'
import { RoadNow } from './components/RoadNow'
import { Timeline } from './components/Timeline'
import { formatClock } from './format'
import { type Deadline, deadlineEnd } from './time'
import { useJson, useNow } from './useJson'

const REFRESH_MS = 5 * 60_000

export default function App() {
  const now = useNow()
  const prices = useJson<UpcomingPrices>('/prices/upcoming', REFRESH_MS)
  const weather = useJson<WeatherForecast>('/weather/forecast', REFRESH_MS)
  const cheapestHour = useJson<Recommendation>('/recommendations/window?duration_minutes=60', REFRESH_MS)
  const history = useJson<WeatherHistory>('/weather/history', REFRESH_MS)
  const road = useJson<RoadConditions>('/road/conditions', 2 * 60_000)
  const presets = useJson<Recommendation[]>('/recommendations', REFRESH_MS)

  const [choice, setChoice] = useState<Choice>({ kind: 'activity', activity: 'sauna' })
  const [deadline, setDeadline] = useState<Deadline>('none')
  const result = useJson<Recommendation>(recommendationPath(choice, deadlineEnd(deadline, now)), REFRESH_MS)

  // Drop the slot that ended since the last refresh, so "now" is always the first one.
  const slots = (prices.data?.slots ?? []).filter((s) => new Date(s.end) > now)
  const presetMinutes: Partial<Record<Activity, number>> = Object.fromEntries(
    (presets.data ?? []).flatMap((r) => (r.activity ? [[r.activity, r.duration_minutes]] : [])),
  )
  const window = result.data?.window
  const highlight =
    result.data && window
      ? {
          start: window.start,
          end: window.end,
          label: `${deviceLabel(result.data, choice)} ${formatClock(window.start)}–${formatClock(window.end)}`,
        }
      : null

  return (
    <div className="page">
      <Header now={now} />
      <main>
        <div className="now-row">
          <NowPrice
            now={now}
            slots={prices.data ? slots : undefined}
            cheapestHour={cheapestHour.data}
            failed={!!prices.error && !prices.data}
          />
          <RoadNow conditions={road.data} failed={!!road.error && !road.data} />
        </div>
        <div className="panel plan">
          <Planner
            now={now}
            choice={choice}
            onChoice={setChoice}
            deadline={deadline}
            onDeadline={setDeadline}
            presetMinutes={presetMinutes}
            result={result.data}
            failed={!!result.error && !result.data}
          />
          <Timeline slots={slots} forecast={weather.data?.hours ?? []} now={now} highlight={highlight} />
        </div>
        <MonthWeather history={history.data} failed={!!history.error && !history.data} />
      </main>
      <footer className="footer">
        <p>
          Hinnat: spot-hinta.fi. Hinnat sisältävät arvonlisäveron, mutta eivät siirtomaksua eivätkä
          sähköyhtiön marginaalia. Euromäärät ovat arvioita laitteen tyypillisen tehon mukaan.
        </p>
        <p>
          Sääennuste, havainnot ja normaalit: Ilmatieteen laitos. Keli: Fintraffic / digitraffic.fi. Molemmat
          avointa dataa (CC BY 4.0).
        </p>
      </footer>
    </div>
  )
}

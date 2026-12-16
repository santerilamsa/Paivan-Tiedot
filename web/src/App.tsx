import { useState } from 'react'
import type {
  Activity,
  Choice,
  Clothing,
  Recommendation,
  RoadConditions,
  Trips,
  UpcomingPrices,
  WeatherForecast,
  WeatherHistory,
} from './api'
import { recommendationPath } from './api'
import { deviceLabel } from './activities'
import { DayClothing } from './components/DayClothing'
import { Header } from './components/Header'
import { MonthWeather } from './components/MonthWeather'
import { NowPrice } from './components/NowPrice'
import { Planner } from './components/Planner'
import { RoadNow } from './components/RoadNow'
import { Timeline } from './components/Timeline'
import { TravelNow } from './components/TravelNow'
import { formatClock } from './format'
import { isChoice, isDeadline, isTripTimes } from './settings'
import { type Deadline, deadlineEnd } from './time'
import { useJson, useNow } from './useJson'
import { useStored } from './useStored'

const REFRESH_MS = 5 * 60_000
const QUARTER_MS = 15 * 60_000

export default function App() {
  const now = useNow()
  const prices = useJson<UpcomingPrices>('/prices/upcoming', REFRESH_MS)
  const weather = useJson<WeatherForecast>('/weather/forecast', REFRESH_MS)
  const clothing = useJson<Clothing>('/weather/clothing', REFRESH_MS)
  const cheapestHour = useJson<Recommendation>('/recommendations/window?duration_minutes=60', REFRESH_MS)
  const history = useJson<WeatherHistory>('/weather/history', REFRESH_MS)
  const road = useJson<RoadConditions>('/road/conditions', 2 * 60_000)
  const presets = useJson<Recommendation[]>('/recommendations', REFRESH_MS)

  const [choice, setChoice] = useStored<Choice>('vartti.choice', { kind: 'activity', activity: 'sauna' }, isChoice)
  const [deadline, setDeadline] = useStored<Deadline>('vartti.deadline', 'today', isDeadline)
  const [tripTimes, setTripTimes] = useStored('vartti.trips', { morning: '08:00', evening: '16:00' }, isTripTimes)
  const trips = `?morning=${tripTimes.morning}&evening=${tripTimes.evening}`
  const driving = useJson<Trips>(`/driving${trips}`, REFRESH_MS)
  const cycling = useJson<Trips>(`/cycling${trips}`, REFRESH_MS)
  const walking = useJson<Trips>(`/walking${trips}`, REFRESH_MS)
  const [startAt, setStartAt] = useState<string>()
  // A picked quarter that has gone by is forgotten rather than sent to be refused.
  const ownStart = startAt && new Date(startAt).getTime() + QUARTER_MS > now.getTime() ? startAt : undefined
  const result = useJson<Recommendation>(
    recommendationPath(choice, deadlineEnd(deadline, now), ownStart),
    REFRESH_MS,
  )

  // Drop the slot that ended since the last refresh, so "now" is always the first one.
  const slots = (prices.data?.slots ?? []).filter((s) => new Date(s.end) > now)
  const presetMinutes: Partial<Record<Activity, number>> = Object.fromEntries(
    (presets.data ?? []).flatMap((r) => (r.activity ? [[r.activity, r.duration_minutes]] : [])),
  )
  const window = result.data?.window
  const minutes = choice.kind === 'custom' ? choice.minutes : (choice.minutes ?? presetMinutes[choice.activity])
  const lastEnd = slots.length ? new Date(slots[slots.length - 1].end).getTime() : 0
  const startOptions = minutes
    ? slots.filter((s) => new Date(s.start).getTime() + minutes * 60_000 <= lastEnd).map((s) => s.start)
    : []
  const chosen = ownStart ? (result.data?.chosen ?? null) : null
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
        <DayClothing
          now={now}
          clothing={clothing.data}
          forecast={weather.data?.hours}
          failed={(!!clothing.error && !clothing.data) || (!!weather.error && !weather.data)}
        />
        <TravelNow
          now={now}
          travel={{ driving: driving.data, cycling: cycling.data, walking: walking.data }}
          failed={[driving, cycling, walking].some((mode) => !!mode.error && !mode.data)}
          times={tripTimes}
          onTimes={setTripTimes}
        />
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
            startAt={ownStart}
            startOptions={startOptions}
            onStartAt={setStartAt}
          />
          <Timeline slots={slots} forecast={weather.data?.hours ?? []} now={now} highlight={highlight} own={chosen} />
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

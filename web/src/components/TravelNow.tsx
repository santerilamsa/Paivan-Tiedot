import { useId } from 'react'
import type { PrecipitationType, RoadLevel, TravelConcern, TravelMode, Trip, Trips } from '../api'
import { formatClock, formatTemperature, relativeDay } from '../format'

export interface TripTimes {
  morning: string
  evening: string
}

interface Props {
  now: Date
  /** A mode is undefined until its answer has arrived. */
  travel: Record<TravelMode, Trips | undefined>
  failed: boolean
  times: TripTimes
  onTimes: (times: TripTimes) => void
}

const MODES: { mode: TravelMode; name: string }[] = [
  { mode: 'driving', name: 'Autolla' },
  { mode: 'cycling', name: 'Pyörällä' },
  { mode: 'walking', name: 'Kävellen' },
]

const TRIPS = [
  { name: 'morning', title: 'Menomatka' },
  { name: 'evening', title: 'Paluumatka' },
] as const

const VERDICT: Record<RoadLevel, string> = {
  normal: 'Hyvä',
  caution: 'Varo',
  slippery: 'Huono',
}

type Severity = Exclude<RoadLevel, 'normal'>

const FALLING: Record<PrecipitationType, Record<Severity, string>> = {
  rain: { caution: 'sataa vähän', slippery: 'sataa runsaasti' },
  snow: { caution: 'sataa vähän lunta', slippery: 'sataa runsaasti lunta' },
  sleet: { caution: 'sataa vähän räntää', slippery: 'sataa runsaasti räntää' },
  freezing: { caution: 'sataa vähän jäätävää vettä', slippery: 'sataa runsaasti jäätävää vettä' },
}

const CONCERN: Record<TravelConcern, Record<Severity, string>> = {
  slippery: { caution: 'voi olla liukasta', slippery: 'on liukasta' },
  cold: { caution: 'on kylmä', slippery: 'on hyytävän kylmä' },
  wind: { caution: 'tuulee reippaasti', slippery: 'tuulee kovaa' },
  rain: FALLING.rain,
}

export function TravelNow({ now, travel, failed, times, onTimes }: Props) {
  const id = useId()
  const find = (mode: TravelMode, name: Trip['name']) => travel[mode]?.trips.find((t) => t.name === name)
  const complete = MODES.every(({ mode }) => travel[mode])

  return (
    <section className="panel travel" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`} className="panel-title">
        Millä kannattaa lähteä?
      </h2>

      <table className="travel-grid" aria-labelledby={`${id}-title`}>
        <thead>
          <tr>
            <td />
            {TRIPS.map(({ name, title }) => {
              // The weather is the same however one travels, so it is told once per trip.
              const trip = MODES.map(({ mode }) => find(mode, name)).find(Boolean)
              return (
                <th key={name} scope="col">
                  <label htmlFor={`${id}-${name}`}>{title}</label>
                  <input
                    id={`${id}-${name}`}
                    type="time"
                    step={900}
                    value={times[name]}
                    onChange={(e) => e.target.value && onTimes({ ...times, [name]: e.target.value })}
                  />
                  {trip && <Reading trip={trip} now={now} />}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody aria-live="polite">
          {MODES.map(({ mode, name: modeName }) => (
            <tr key={mode}>
              <th scope="row">{modeName}</th>
              {TRIPS.map(({ name }) => {
                const trip = find(mode, name)
                return <td key={name}>{trip && <Verdict trip={trip} />}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>

      {!complete && (
        <p className="notice">
          {failed ? 'Matka-arviota ei saatu haettua. Tarkista, että palvelin on käynnissä.' : 'Arvioidaan keliä…'}
        </p>
      )}

      <p className="panel-source">
        Liukkausarvio koskee ajorataa (Vt 4). Pyörätiet ja jalkakäytävät voivat olla liukkaampia.
      </p>
    </section>
  )
}

function Reading({ trip, now }: { trip: Trip; now: Date }) {
  return (
    <>
      <span className="travel-reading">
        {relativeDay(trip.at, now)} klo {formatClock(trip.at)}
        {trip.temperature_c !== null && `, ${formatTemperature(trip.temperature_c).replace(' ', ' ')}`}
        {trip.wind_speed_ms !== null && `, tuuli ${Math.round(trip.wind_speed_ms)} m/s`}
      </span>
      {trip.level && !trip.road_known && (
        <span className="travel-reading">Liukkaudesta ei ole vielä tietoa.</span>
      )}
    </>
  )
}

function Verdict({ trip }: { trip: Trip }) {
  if (!trip.level) return <p className="travel-why">Ei vielä ennustetta</p>

  const words = { ...CONCERN, rain: FALLING[trip.precipitation_type ?? 'rain'] }
  const parts = trip.reasons.flatMap((r) => (r.level === 'normal' ? [] : [words[r.concern][r.level]]))
  const why = new Intl.ListFormat('fi-FI').format(parts)

  return (
    <>
      <p className={`travel-verdict level-${trip.level}`}>
        <span className="road-dot" aria-hidden="true" />
        {VERDICT[trip.level]}
      </p>
      {why && <p className="travel-why">{why.charAt(0).toUpperCase() + why.slice(1)}</p>}
    </>
  )
}

import { useId } from 'react'
import type { Cycling, CyclingConcern, CyclingTrip, RoadLevel } from '../api'
import { formatClock, formatTemperature, relativeDay } from '../format'

export interface TripTimes {
  morning: string
  evening: string
}

interface Props {
  now: Date
  cycling: Cycling | undefined
  failed: boolean
  times: TripTimes
  onTimes: (times: TripTimes) => void
}

const TRIP_NAME = { morning: 'Menomatka', evening: 'Paluumatka' }

const VERDICT: Record<RoadLevel, string> = {
  normal: 'Hyvä keli',
  caution: 'Käy, mutta varo',
  slippery: 'Ei kannata',
}

const CONCERN: Record<CyclingConcern, Record<Exclude<RoadLevel, 'normal'>, string>> = {
  slippery: { caution: 'voi olla liukasta', slippery: 'on liukasta' },
  cold: { caution: 'on kylmä', slippery: 'on hyytävän kylmä' },
  wind: { caution: 'tuulee reippaasti', slippery: 'tuulee kovaa' },
  rain: { caution: 'sataa vähän', slippery: 'sataa runsaasti' },
}

export function CyclingNow({ now, cycling, failed, times, onTimes }: Props) {
  const id = useId()

  return (
    <section className="panel cycling" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`} className="panel-title">
        Kannattaako pyöräillä?
      </h2>

      <div className="trips">
        {(['morning', 'evening'] as const).map((name) => {
          const trip = cycling?.trips.find((t) => t.name === name)
          return (
            <div key={name} className="trip">
              <label htmlFor={`${id}-${name}`}>{TRIP_NAME[name]}</label>
              <input
                id={`${id}-${name}`}
                type="time"
                step={900}
                value={times[name]}
                onChange={(e) => e.target.value && onTimes({ ...times, [name]: e.target.value })}
              />
              {trip && <Verdict trip={trip} now={now} />}
            </div>
          )
        })}
      </div>

      {!cycling && (
        <p className="notice">
          {failed ? 'Pyöräilyarviota ei saatu haettua. Tarkista, että palvelin on käynnissä.' : 'Arvioidaan keliä…'}
        </p>
      )}

      <p className="panel-source">
        Liukkausarvio koskee ajorataa (Vt 4). Pyörätiet voivat olla liukkaampia.
      </p>
    </section>
  )
}

function Verdict({ trip, now }: { trip: CyclingTrip; now: Date }) {
  const when = `${relativeDay(trip.at, now)} klo ${formatClock(trip.at)}`
  if (!trip.level) {
    return <p className="notice">Sääennustetta ei ole vielä: {when}.</p>
  }

  return (
    <div aria-live="polite">
      <p className={`trip-verdict level-${trip.level}`}>
        {trip.level === 'normal' && !trip.road_known ? 'Sää on hyvä' : VERDICT[trip.level]}
      </p>
      <p className="trip-why">{why(trip)}</p>
      <p className="trip-reading">
        {when}
        {trip.temperature_c !== null && `, ${formatTemperature(trip.temperature_c)}`}
        {trip.wind_speed_ms !== null && `, tuuli ${Math.round(trip.wind_speed_ms)} m/s`}
      </p>
    </div>
  )
}

function why(trip: CyclingTrip): string {
  const parts = trip.reasons.flatMap((r) => (r.level === 'normal' ? [] : [CONCERN[r.concern][r.level]]))
  const text = parts.length ? `${new Intl.ListFormat('fi-FI').format(parts)}.` : 'Ei erityistä huomioitavaa.'
  const sentence = text.charAt(0).toUpperCase() + text.slice(1)
  return trip.road_known ? sentence : `${sentence} Liukkaudesta ei ole vielä tietoa.`
}

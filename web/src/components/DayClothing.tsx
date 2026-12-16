import { useId } from 'react'
import type { Clothing, ClothingExtra, ForecastHour, Outfit, PrecipitationType } from '../api'
import { formatTemperature } from '../format'
import { amountPhrase, isWet } from '../precipitation'
import { localDate, localHourMinute } from '../time'
import { Key } from './Key'

interface Props {
  now: Date
  clothing: Clothing | undefined
  forecast: ForecastHour[] | undefined
  failed: boolean
}

// The same daytime as the recommendation covers.
const DAY_START = 7
const DAY_END = 21
const HOUR_MS = 3600_000
const BAR_PX = 40

const OUTFIT: Record<Outfit, string> = {
  summer: 'Kevyet kesävaatteet',
  light: 'Pitkähihainen tai ohut takki',
  midseason: 'Välikausitakki',
  winter: 'Talvitakki, pipo ja hanskat',
  warm_winter: 'Paksu talvitakki, kerrasto, pipo, kaulaliina ja hanskat',
  arctic: 'Untuvatakki, kerrasto, paksut lapaset ja kasvot suojaan',
}

const EXTRA: Record<ClothingExtra, string> = {
  windproof: 'Tuulenpitävä päällimmäinen kerros',
  rainwear: 'Sadevaate',
  waterproof_shoes: 'Vedenpitävät kengät',
  grip: 'Liukuesteet kenkiin',
}

type Kind = PrecipitationType | 'unknown'

const LEGEND: Record<Kind, string> = {
  snow: 'lumi',
  sleet: 'räntä',
  rain: 'vesi',
  freezing: 'jäätävä sade',
  unknown: 'sade',
}

export function DayClothing({ now, clothing, forecast, failed }: Props) {
  const id = useId()
  const tomorrow = clothing !== undefined && clothing.date > localDate(now)

  return (
    <section className="panel clothing" aria-labelledby={id}>
      <h2 id={id} className="panel-title">
        Mitä päälle {tomorrow ? 'huomenna' : 'tänään'}?
      </h2>
      {clothing && forecast ? (
        <Day clothing={clothing} hours={daytime(forecast, clothing.date, now)} />
      ) : (
        <p className="notice">
          {failed ? 'Säätietoja ei saatu haettua. Tarkista, että palvelin on käynnissä.' : 'Haetaan säätä…'}
        </p>
      )}
    </section>
  )
}

/** The forecast hours of `date`'s daytime that have not gone by. */
function daytime(forecast: ForecastHour[], date: string, now: Date): ForecastHour[] {
  return forecast.filter((h) => {
    const at = new Date(h.time)
    const { hour } = localHourMinute(at)
    return localDate(at) === date && hour >= DAY_START && hour < DAY_END && at.getTime() > now.getTime() - HOUR_MS
  })
}

function Day({ clothing, hours }: { clothing: Clothing; hours: ForecastHour[] }) {
  const { outfit, extras, feels_like_min_c: low, feels_like_max_c: high } = clothing
  if (!outfit || low === null || high === null || hours.length === 0) {
    return <p className="notice">Ennuste ei vielä ulotu tälle päivälle.</p>
  }

  const totals = new Map<Kind, number>()
  for (const h of hours) {
    const kind = h.precipitation_type ?? 'unknown'
    totals.set(kind, (totals.get(kind) ?? 0) + (h.precipitation_mm ?? 0))
  }
  const falling = [...totals].filter(([, mm]) => mm >= 0.05)
  const sentence = falling.length
    ? falling.map(([kind, mm]) => amountPhrase(kind === 'unknown' ? null : kind, mm)).join(', ')
    : 'poutaa'
  // A light day is drawn against 2 mm an hour, so a drizzle does not look like a downpour.
  const scale = Math.max(2, ...hours.map((h) => h.precipitation_mm ?? 0))
  const kinds = [...new Set(hours.filter(isWet).map((h) => h.precipitation_type ?? 'unknown'))]
  const degrees = (celsius: number) => formatTemperature(celsius).replace(' °C', '')

  return (
    <>
      <p className="outfit">{OUTFIT[outfit]}</p>
      <p className="outfit-detail">
        Tuntuu kuin {degrees(low)}…{formatTemperature(high)} klo {localHourMinute(new Date(hours[0].time)).hour}–
        {DAY_END}. {sentence.charAt(0).toUpperCase() + sentence.slice(1)}.
      </p>
      {extras.length > 0 && (
        <ul className="extras" aria-label="Lisäksi">
          {extras.map((extra) => (
            <li key={extra}>{EXTRA[extra]}</li>
          ))}
        </ul>
      )}

      <ol className="day-hours" aria-label="Sää tunneittain">
        {hours.map((h) => {
          const felt = h.feels_like_c ?? h.temperature_c
          const kind = h.precipitation_type ?? 'unknown'
          return (
            <li key={h.time} className="day-hour">
              <span className="day-hour-time">{String(localHourMinute(new Date(h.time)).hour).padStart(2, '0')}</span>
              {kinds.length > 0 && (
                <span className="day-hour-fall" aria-hidden="true">
                  {isWet(h) && (
                    <span
                      className={`fall-bar fall-${kind}`}
                      style={{ height: Math.max(7, (h.precipitation_mm / scale) * BAR_PX) }}
                    />
                  )}
                </span>
              )}
              <span className="day-hour-temp">{felt === null ? '–' : `${degrees(felt)}°`}</span>
              {isWet(h) && (
                <span className="visually-hidden">{amountPhrase(h.precipitation_type, h.precipitation_mm)}</span>
              )}
            </li>
          )
        })}
      </ol>
      {kinds.length > 0 && (
        <p className="timeline-legend day-legend">
          {kinds.map((kind) => (
            <Key key={kind} swatch={`fall-${kind}`}>
              {LEGEND[kind]}
            </Key>
          ))}
          <span>Pylvään korkeus on sademäärä, luku tuntuva lämpötila.</span>
        </p>
      )}
    </>
  )
}

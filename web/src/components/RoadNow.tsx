import type { RoadConditions, RoadLevel } from '../api'
import { formatClock, formatTemperature } from '../format'
import { findingText, levelNow, readingText, ROAD_LEVEL_TITLE } from '../road'

interface Props {
  conditions: RoadConditions | undefined
  failed: boolean
}

const CELL_LABEL: Record<RoadLevel, string> = {
  normal: 'normaali',
  caution: 'varo',
  slippery: 'liukas',
}

export function RoadNow({ conditions, failed }: Props) {
  return (
    <section className="panel road" aria-labelledby="road-title">
      <h2 id="road-title" className="panel-title">
        Keli nyt
      </h2>
      {conditions ? (
        <Conditions conditions={conditions} />
      ) : (
        <p className="notice">
          {failed
            ? 'Kelitietoja ei saatu haettua. Tarkista, että palvelin on käynnissä.'
            : 'Haetaan kelitietoja…'}
        </p>
      )}
    </section>
  )
}

function Conditions({ conditions }: { conditions: RoadConditions }) {
  const { observation } = conditions
  const reading = observation?.current ? readingText(observation) : null
  const nowLevel = observation?.current ? levelNow(conditions) : null

  return (
    <>
      <p className={`road-level level-${conditions.level}`}>
        <span className="road-dot" aria-hidden="true" />
        {ROAD_LEVEL_TITLE[conditions.level]}
      </p>
      <div className="road-why">
        {conditions.findings.length > 0 ? (
          conditions.findings.map((f) => <p key={`${f.reason}-${f.at}`}>{findingText(f)}</p>)
        ) : (
          <p>Ei merkkejä liukkaudesta seuraavan kuuden tunnin aikana.</p>
        )}
        {reading && <p className="road-reading">{reading}</p>}
      </div>

      <ol className="road-cells" aria-label="Keli tunneittain">
        {nowLevel && (
          <li className={`road-cell level-${nowLevel}`}>
            <span className="road-cell-time">nyt</span>
            <span className="road-cell-bar" aria-hidden="true" />
            <span className="road-cell-temp">
              {observation?.road_c != null ? formatTemperature(observation.road_c).replace(' °C', '°') : '–'}
            </span>
            <span className="visually-hidden">{CELL_LABEL[nowLevel]}</span>
          </li>
        )}
        {conditions.forecast.map((f) => (
          <li key={f.time} className={`road-cell level-${f.level}`}>
            <span className="road-cell-time">{formatClock(f.time)}</span>
            <span className="road-cell-bar" aria-hidden="true" />
            <span className="road-cell-temp">
              {f.road_c !== null ? formatTemperature(f.road_c).replace(' °C', '°') : '–'}
            </span>
            <span className="visually-hidden">{CELL_LABEL[f.level]}</span>
          </li>
        ))}
      </ol>

      <p className="panel-source">
        {observation
          ? observation.current
            ? `${conditions.station}, mitattu klo ${formatClock(observation.measured_at)}. Ennuste: ${conditions.section}.`
            : `${conditions.station} ei ole mitannut tunnin sisällä. Ennuste: ${conditions.section}.`
          : `Ennuste: ${conditions.section}.`}{' '}
        Pyörätiet ja jalkakäytävät voivat olla tietä liukkaampia.
      </p>
    </>
  )
}

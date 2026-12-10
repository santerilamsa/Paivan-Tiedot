import { scaleBand, scaleLinear } from 'd3-scale'
import { useRef, useState } from 'react'
import type { HistoryDay, WeatherHistory } from '../api'
import { anomalyPhrase, formatDay, formatDifference, formatMeasured, formatTemperature } from '../format'
import { useWidth } from '../useWidth'
import { Key } from './Key'

interface Props {
  history: WeatherHistory | undefined
  failed: boolean
}

const HEIGHT = 180
/** Narrower day columns than this cannot hold a temperature; the tooltip still has it. */
const LABEL_STEP = 28
const MARGIN = { top: 10, right: 6, bottom: 26, left: 62 }

const monthName = new Intl.DateTimeFormat('fi-FI', { month: 'long', timeZone: 'UTC' })

/** "Joulukuu" from "2026-12-01". */
function monthTitle(month: string): string {
  const name = monthName.format(new Date(`${month}T00:00:00Z`))
  return name.charAt(0).toUpperCase() + name.slice(1)
}

export function MonthWeather({ history, failed }: Props) {
  if (!history) {
    return failed ? (
      <section className="panel month" aria-labelledby="month-title">
        <h2 id="month-title" className="panel-title">Kuukausi tähän asti</h2>
        <p className="notice">Säähistoriaa ei saatu haettua. Tarkista, että palvelin on käynnissä.</p>
      </section>
    ) : null
  }

  const { anomaly_c: anomaly, mean_c: mean, normal_c: normal } = history
  const tone = anomaly === null || Math.abs(anomaly) < 0.5 ? 'usual' : anomaly > 0 ? 'warmer' : 'colder'

  return (
    <section className="panel month" aria-labelledby="month-title">
      <h2 id="month-title" className="panel-title">{monthTitle(history.month)} tähän asti</h2>
      {anomaly === null || mean === null || normal === null ? (
        <p className="notice">
          Vertailu alkaa, kun kuun ensimmäisen päivän keskilämpö on mitattu. Yleensä se on valmis
          seuraavana aamuna.
        </p>
      ) : (
        <>
          <p className={`month-lead tone-${tone}`}>{anomalyPhrase(anomaly)}</p>
          <p className="month-detail">
            Keskilämpö {formatMeasured(mean)}, normaali näille päiville {formatMeasured(normal)}.
          </p>
          <p className="timeline-legend month-legend">
            <Key swatch="tone-warmer">lämpimämpi</Key>
            <Key swatch="tone-colder">kylmempi kuin normaali</Key>
          </p>
          <p className="month-help">
            Punainen ei tarkoita plussaa: pylväs näyttää, paljonko päivä erosi normaalista.
          </p>
          <MonthPlot history={history} />
        </>
      )}
      <p className="panel-source">
        {history.station}, vertailukausi {history.normal_period}.
      </p>
    </section>
  )
}

/** Mounted only once there is data, so the width is measured from the box that exists. */
function MonthPlot({ history }: { history: WeatherHistory }) {
  const box = useRef<HTMLDivElement>(null)
  const width = useWidth(box)
  return (
    <div className="month-plot" ref={box}>
      {width > 0 && <Plot history={history} width={width} />}
    </div>
  )
}

function Plot({ history, width }: { history: WeatherHistory; width: number }) {
  const [hovered, setHovered] = useState<HistoryDay | null>(null)

  const numbers = Array.from({ length: history.days_in_month }, (_, i) => i + 1)
  const x = scaleBand<number>()
    .domain(numbers)
    .range([MARGIN.left, width - MARGIN.right])
    .paddingInner(0.25)
  // Symmetric, so warmer and colder read alike; at least ±4° so a mild month stays flat.
  const extent = Math.max(4, ...history.days.map((d) => Math.abs(d.anomaly_c))) * 1.4
  const y = scaleLinear()
    .domain([-extent, extent])
    .range([HEIGHT - MARGIN.bottom, MARGIN.top])
  const byNumber = new Map(history.days.map((d) => [dayNumber(d.date), d]))
  const center = (n: number) => x(n)! + x.bandwidth() / 2

  function onPointerMove(event: React.PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    const n = Math.floor((event.clientX - rect.left - MARGIN.left) / x.step()) + 1
    setHovered(byNumber.get(n) ?? null)
  }

  return (
    <>
      <svg
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={describe(history.days)}
        onPointerMove={onPointerMove}
        onPointerLeave={() => setHovered(null)}
      >
        <defs>
          <Fade id="day-warmer" />
          <Fade id="day-colder" down />
        </defs>
        {y.ticks(4).map((value) => (
          <g key={value} className={value === 0 ? 'normal-line' : 'grid'}>
            <line x1={MARGIN.left} x2={width - MARGIN.right} y1={y(value)} y2={y(value)} />
            <text x={MARGIN.left - 6} y={y(value)} dy="0.32em" textAnchor="end">
              {value === 0 ? 'normaali' : `${value > 0 ? '+' : '−'}${Math.abs(value)}°`}
            </text>
          </g>
        ))}
        {numbers.map((n) => {
          const day = byNumber.get(n)
          if (!day) {
            return <circle key={n} className="day-pending" cx={center(n)} cy={y(0)} r={1.75} />
          }
          const top = y(Math.max(0, day.anomaly_c))
          const bottom = y(Math.min(0, day.anomaly_c))
          return (
            <rect
              key={n}
              className={`day-bar tone-${day.anomaly_c >= 0 ? 'warmer' : 'colder'}${hovered === day ? ' hovered' : ''}`}
              x={x(n)}
              width={x.bandwidth()}
              y={top}
              height={Math.max(bottom - top, 1)}
              rx={Math.min(3, x.bandwidth() / 4)}
              style={{ '--i': n } as React.CSSProperties}
            />
          )
        })}
        {x.step() >= LABEL_STEP &&
          history.days.map((d) => (
            <text
              key={d.date}
              className="day-temp"
              x={center(dayNumber(d.date))}
              y={y(d.anomaly_c) + (d.anomaly_c >= 0 ? -5 : 14)}
              textAnchor="middle"
            >
              {formatTemperature(d.mean_c).replace(' °C', '°')}
            </text>
          ))}
        {numbers
          .filter((n) => n === 1 || n % 5 === 0)
          .map((n) => (
            <text key={n} className="day-tick" x={center(n)} y={HEIGHT - 8} textAnchor="middle">
              {n}
            </text>
          ))}
      </svg>
      {x.step() >= LABEL_STEP && <p className="month-help">Luku pylvään päässä on päivän keskilämpö.</p>}
      {hovered && (
        <div
          className="tip"
          style={{ left: Math.min(Math.max(center(dayNumber(hovered.date)), 110), width - 110) }}
          aria-hidden="true"
        >
          <span className="tip-time">{formatDay(`${hovered.date}T12:00:00Z`)}</span>{' '}
          {formatMeasured(hovered.mean_c)}, normaali {formatMeasured(hovered.normal_c)} (
          {formatDifference(hovered.anomaly_c)})
        </div>
      )}
    </>
  )
}

/** A bar that is brightest at its tip and fades towards the normal line. The colour comes
from CSS, via the gradient's id, and a bar below the line fades upwards. */
function Fade({ id, down = false }: { id: string; down?: boolean }) {
  return (
    <linearGradient id={id} className={id} x1="0" y1={down ? 1 : 0} x2="0" y2={down ? 0 : 1}>
      <stop offset="0" className="fade-tip" />
      <stop offset="1" className="fade-base" />
    </linearGradient>
  )
}

function dayNumber(date: string): number {
  return Number(date.slice(8, 10))
}

function describe(days: HistoryDay[]): string {
  const warmest = days.reduce((a, b) => (b.anomaly_c > a.anomaly_c ? b : a))
  const coldest = days.reduce((a, b) => (b.anomaly_c < a.anomaly_c ? b : a))
  return (
    `Päivien keskilämpö verrattuna normaaliin, ${days.length} päivää mitattu. ` +
    `Normaaliin nähden lämpimin oli ${dayNumber(warmest.date)}. päivä (${formatDifference(warmest.anomaly_c)}), ` +
    `kylmin ${dayNumber(coldest.date)}. päivä (${formatDifference(coldest.anomaly_c)}).`
  )
}

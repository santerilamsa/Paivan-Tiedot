import { scaleLinear, scaleTime } from 'd3-scale'
import { useRef, useState } from 'react'
import type { ForecastHour, PriceSlot } from '../api'
import { formatCents, formatClock, formatDay, formatTemperature, LEVEL_LABEL } from '../format'
import { nightsBetween } from '../night'
import { amountPhrase, isWet } from '../precipitation'
import { hourAt, temperatureRuns } from '../temperature'
import { localHourMinute } from '../time'
import { useWidth } from '../useWidth'
import { Key } from './Key'

export interface Highlight {
  start: string
  end: string
  label: string
}

interface Props {
  slots: PriceSlot[]
  /** Hourly forecast; drawn as a line when there is one. */
  forecast: ForecastHour[]
  now: Date
  highlight: Highlight | null
  /** The user's own start time, marked under the bars. */
  own?: { start: string; end: string } | null
}

const HEIGHT = 260
const MARGIN = { top: 56, right: 38, bottom: 34, left: 34 }

export function Timeline({ slots, forecast, now, highlight, own }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const width = useWidth(box)

  return (
    <section className="timeline" aria-labelledby="timeline-title">
      <h3 id="timeline-title" className="visually-hidden">
        Tulevat vartit
      </h3>
      <p className="timeline-legend">
        <Key swatch="level-cheap">halpa</Key>
        <Key swatch="level-normal">tavallinen</Key>
        <Key swatch="level-expensive">kallis</Key>
        <Key swatch="swatch-night">pimeää</Key>
        {forecast.length > 0 && <Key swatch="swatch-line">lämpötila</Key>}
        {own && <Key swatch="swatch-own">oma aika</Key>}
      </p>
      <div className="timeline-plot" ref={box}>
        {slots.length === 0 ? (
          <p className="notice">Kaavio näkyy, kun hinnat on haettu.</p>
        ) : (
          width > 0 && <Plot slots={slots} forecast={forecast} now={now} highlight={highlight} own={own} width={width} />
        )}
      </div>
    </section>
  )
}

function Plot({ slots: visible, forecast, now, highlight, own, width }: Props & { width: number }) {
  const [hovered, setHovered] = useState<PriceSlot | null>(null)

  const from = new Date(visible[0].start)
  const to = new Date(visible[visible.length - 1].end)
  const x = scaleTime().domain([from, to]).range([MARGIN.left, Math.max(width - MARGIN.right, MARGIN.left + 1)])
  const prices = visible.map((s) => s.price_with_tax)
  const y = scaleLinear()
    .domain([Math.min(0, ...prices), Math.max(...prices) * 1.08])
    .range([HEIGHT - MARGIN.bottom, MARGIN.top])
    .nice(4)
  const gap = x(new Date(from.getTime() + 15 * 60_000)) - x(from) > 3 ? 1 : 0
  const nights = nightsBetween(from, to)
  const pxPerHour = (x(to) - x(from)) / ((to.getTime() - from.getTime()) / 3600_000)
  const ticks = hourTicks(visible, pxPerHour * 3 >= 44 ? 3 : pxPerHour * 6 >= 44 ? 6 : 12)
  const nowX = x(now)
  const nowVisible = now >= from && now <= to
  const runs = temperatureRuns(forecast, from, to)
  const celsius = runs.flat().map((p) => p.celsius)
  const t =
    celsius.length > 0
      ? scaleLinear()
          .domain([Math.min(...celsius) - 1, Math.max(...celsius) + 1])
          .range([HEIGHT - MARGIN.bottom - 10, MARGIN.top + 10])
          .nice(3)
      : null
  const plotRight = width - MARGIN.right
  const hoveredHour = hovered ? hourAt(forecast, new Date(hovered.start)) : undefined
  const lit = highlight && clampRange(x, new Date(highlight.start), new Date(highlight.end), from, to)

  const ownRange = own && clampRange(x, new Date(own.start), new Date(own.end), from, to)

  function onPointerMove(event: React.PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    const at = x.invert(event.clientX - rect.left)
    setHovered(visible.find((s) => new Date(s.start) <= at && at < new Date(s.end)) ?? null)
  }

  return (
    <>
      {(
          <svg
            width={width}
            height={HEIGHT}
            role="img"
            aria-label={describe(visible, highlight, celsius)}
            onPointerMove={onPointerMove}
            onPointerLeave={() => setHovered(null)}
          >
            <defs>
              {(['cheap', 'normal', 'expensive'] as const).map((level) => (
                <linearGradient key={level} id={`bar-${level}`} className={`bar-${level}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0" className="fade-tip" />
                  <stop offset="1" className="fade-base" />
                </linearGradient>
              ))}
            </defs>
            {nights.map((n) => (
              <rect
                key={n.start.toISOString()}
                className="night"
                x={x(n.start)}
                width={x(n.end) - x(n.start)}
                y={0}
                height={HEIGHT - MARGIN.bottom}
              />
            ))}
            {y.ticks(4).map((price) => (
              <g key={price} className="grid">
                <line x1={MARGIN.left} x2={plotRight} y1={y(price)} y2={y(price)} />
                <text x={MARGIN.left - 6} y={y(price)} dy="0.32em" textAnchor="end">
                  {formatCents(price).replace(',0', '')}
                </text>
              </g>
            ))}
            <text className="axis-unit" x={MARGIN.left - 6} y={MARGIN.top - 22} textAnchor="end">
              snt
            </text>
            {visible.map((s, i) => {
              const x0 = x(new Date(s.start))
              const inWindow =
                highlight !== null &&
                new Date(s.start) >= new Date(highlight.start) &&
                new Date(s.end) <= new Date(highlight.end)
              const top = y(Math.max(0, s.price_with_tax))
              const bottom = y(Math.min(0, s.price_with_tax))
              return (
                <rect
                  key={s.start}
                  className={`bar level-${s.level}${inWindow ? ' lit' : highlight ? ' dim' : ''}${hovered === s ? ' hovered' : ''}`}
                  x={x0}
                  width={Math.max(x(new Date(s.end)) - x0 - gap, 0.5)}
                  y={top}
                  height={Math.max(bottom - top, 1)}
                  rx={gap ? 1.5 : 0}
                  style={{ '--i': i } as React.CSSProperties}
                />
              )
            })}
            <line className="baseline" x1={MARGIN.left} x2={plotRight} y1={y(0)} y2={y(0)} />
            {ownRange && (
              <rect
                className="own-range"
                x={ownRange.left}
                width={ownRange.width}
                y={HEIGHT - MARGIN.bottom + 1}
                height={5}
                rx={2}
              />
            )}
            {ticks.map((t) => (
              <g key={t.at.toISOString()} className={`tick${t.midnight ? ' midnight' : ''}`}>
                <line x1={x(t.at)} x2={x(t.at)} y1={HEIGHT - MARGIN.bottom} y2={HEIGHT - MARGIN.bottom + 5} />
                <text x={x(t.at)} y={HEIGHT - MARGIN.bottom + 20} textAnchor="middle">
                  {t.midnight ? formatDay(t.at) : t.label}
                </text>
              </g>
            ))}
            {t && (
              <g className="temperature">
                <clipPath id="plot-area">
                  <rect x={MARGIN.left} y={0} width={plotRight - MARGIN.left} height={HEIGHT} />
                </clipPath>
                {t.ticks(3).map((c) => (
                  <text key={c} className="temperature-tick" x={plotRight + 6} y={t(c)} dy="0.32em">
                    {formatTemperature(c).replace(' °C', '°')}
                  </text>
                ))}
                <g clipPath="url(#plot-area)">
                  {runs.map((run) => {
                    const d = run.map((p, i) => `${i ? 'L' : 'M'}${x(p.time)},${t(p.celsius)}`).join('')
                    return (
                      <g key={run[0].time.toISOString()}>
                        <path className="temperature-halo" d={d} />
                        <path className="temperature-line" d={d} />
                      </g>
                    )
                  })}
                </g>
              </g>
            )}
            {nowVisible && (
              <g className="now-marker">
                <line x1={nowX} x2={nowX} y1={24} y2={HEIGHT - MARGIN.bottom} />
                <text x={nowX + 5} y={MARGIN.top - 4}>
                  nyt
                </text>
              </g>
            )}
          </svg>
        )}
        {lit && (
          <div
            className={`bracket align-${labelAlign(lit, width)}`}
            style={{ left: lit.left, width: lit.width }}
            aria-hidden="true"
          >
            <span className="bracket-label">{highlight!.label}</span>
          </div>
        )}
        {hovered && (
          <div
            className="tip"
            style={{ left: Math.min(Math.max(x(new Date(hovered.start)), 70), width - 70) }}
            aria-hidden="true"
          >
            <span className="tip-time">
              {formatClock(hovered.start)}–{formatClock(hovered.end)}
            </span>{' '}
            {formatCents(hovered.price_with_tax)} snt/kWh, {LEVEL_LABEL[hovered.level]}
            {hoveredHour?.temperature_c != null && `, ${formatTemperature(hoveredHour.temperature_c)}`}
            {isWet(hoveredHour) && `, ${amountPhrase(hoveredHour.precipitation_type, hoveredHour.precipitation_mm)}`}
          </div>
        )}
    </>
  )
}

interface Tick {
  at: Date
  label: string
  midnight: boolean
}

/** A tick every `step` hours on Oulu's clock, with the date at midnight. */
function hourTicks(slots: PriceSlot[], step: number): Tick[] {
  const ticks: Tick[] = []
  for (const slot of slots) {
    const at = new Date(slot.start)
    const { hour, minute } = localHourMinute(at)
    if (minute === 0 && hour % step === 0) {
      ticks.push({ at, label: String(hour).padStart(2, '0'), midnight: hour === 0 })
    }
  }
  return ticks
}

/** Keep the bracket's label inside the chart when the window sits near either edge. */
function labelAlign(range: { left: number; width: number }, width: number): 'start' | 'center' | 'end' {
  const middle = range.left + range.width / 2
  if (middle < 90) return 'start'
  if (middle > width - 90) return 'end'
  return 'center'
}

function clampRange(
  x: (d: Date) => number,
  start: Date,
  end: Date,
  from: Date,
  to: Date,
): { left: number; width: number } | null {
  const s = start < from ? from : start
  const e = end > to ? to : end
  if (e <= s) return null
  return { left: x(s), width: x(e) - x(s) }
}

function describe(slots: PriceSlot[], highlight: Highlight | null, celsius: number[]): string {
  const prices = slots.map((s) => s.price_with_tax)
  const cheapest = slots[prices.indexOf(Math.min(...prices))]
  const dearest = slots[prices.indexOf(Math.max(...prices))]
  const parts = [
    `Sähkön hinta vartteina nykyhetkestä ${formatDay(new Date(new Date(slots[slots.length - 1].end).getTime() - 1))} loppuun.`,
    `Halvin vartti klo ${formatClock(cheapest.start)}, ${formatCents(cheapest.price_with_tax)} snt/kWh.`,
    `Kallein vartti klo ${formatClock(dearest.start)}, ${formatCents(dearest.price_with_tax)} snt/kWh.`,
  ]
  if (celsius.length) {
    parts.push(
      `Lämpötila ${formatTemperature(Math.min(...celsius))}…${formatTemperature(Math.max(...celsius))}.`,
    )
  }
  if (highlight) {
    parts.push(`Korostettu jakso: ${highlight.label}.`)
  }
  return parts.join(' ')
}

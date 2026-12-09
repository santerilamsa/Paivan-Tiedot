import type { PriceSlot, Recommendation } from '../api'
import { formatCents, formatClock, LEVEL_LABEL, relativeDay } from '../format'

interface Props {
  now: Date
  /** Upcoming slots, the running one first. */
  slots: PriceSlot[] | undefined
  cheapestHour: Recommendation | undefined
  failed: boolean
}

export function NowPrice({ now, slots, cheapestHour, failed }: Props) {
  const current = slots?.find((s) => new Date(s.start) <= now && now < new Date(s.end))

  return (
    <section className="panel now" aria-labelledby="now-title">
      <h2 id="now-title" className="panel-title">
        Sähkö nyt
      </h2>
      {current ? (
        <>
          <p className={`now-price level-${current.level}`}>
            <span className="now-value">{formatCents(current.price_with_tax)}</span>
            <span className="now-unit">snt/kWh</span>
            <span className="now-level">{LEVEL_LABEL[current.level]}</span>
          </p>
          <p className="now-summary">
            {summary(slots!, cheapestHour, now)}
          </p>
        </>
      ) : (
        <p className="notice">
          {failed
            ? 'Hintoja ei saatu haettua. Tarkista, että palvelin on käynnissä, ja lataa sivu uudelleen.'
            : slots
              ? 'Tämän vartin hintaa ei ole vielä haettu. Palvelin hakee hinnat kerran tunnissa.'
              : 'Haetaan hintoja…'}
        </p>
      )}
    </section>
  )
}

function summary(slots: PriceSlot[], cheapestHour: Recommendation | undefined, now: Date): string {
  const prices = slots.map((s) => s.price_with_tax)
  const range = `Tulevat vartit ${formatCents(Math.min(...prices))}–${formatCents(Math.max(...prices))} snt/kWh.`
  const window = cheapestHour?.window
  if (!window) return range
  return `${range} Halvin tunti alkaa ${relativeDay(window.start, now)} klo ${formatClock(window.start)}.`
}

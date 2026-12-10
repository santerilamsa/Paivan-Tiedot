import { useId, useState } from 'react'
import type { Activity, Choice, Recommendation } from '../api'
import { ACTIVITIES, ACTIVITY_NAME, deviceObject, formatDuration } from '../activities'
import { formatCents, formatClock, formatEuros, formatPercent, relativeDay } from '../format'
import type { Deadline } from '../time'

const DEADLINES: { value: Deadline; label: string }[] = [
  { value: 'today', label: 'tänään' },
  { value: 'morning', label: 'huomisaamuna klo 7' },
  { value: 'day', label: 'vuorokauden sisällä' },
  { value: 'none', label: 'ei rajaa' },
]

const MAX_MINUTES = 24 * 60
const STEP = 15

interface Props {
  now: Date
  choice: Choice
  onChoice: (choice: Choice) => void
  deadline: Deadline
  onDeadline: (deadline: Deadline) => void
  presetMinutes: Partial<Record<Activity, number>>
  result: Recommendation | undefined
  failed: boolean
  /** The user's own start time, as sent to the API; undefined until picked. */
  startAt: string | undefined
  /** Quarter-hour starts for which the whole run has published prices. */
  startOptions: string[]
  onStartAt: (startAt: string | undefined) => void
}

export function Planner(props: Props) {
  const { choice, onChoice, deadline, onDeadline, presetMinutes } = props
  const ids = useId()
  const [customText, setCustomText] = useState(choice.kind === 'custom' ? String(choice.minutes) : '90')
  const [customName, setCustomName] = useState(choice.kind === 'custom' ? choice.name : '')
  const customMinutes = parseMinutes(customText)

  function pickCustom(text: string, name: string) {
    setCustomText(text)
    setCustomName(name)
    const minutes = parseMinutes(text)
    if (minutes) onChoice({ kind: 'custom', minutes, name })
  }

  return (
    <section className="planner" aria-labelledby={`${ids}-title`}>
      <h2 id={`${ids}-title`} className="panel-title">
        Milloin laitan päälle?
      </h2>

      <div className="choices" role="group" aria-label="Mitä olet käynnistämässä">
        {ACTIVITIES.map((activity) => {
          const minutes = presetMinutes[activity]
          const selected = choice.kind === 'activity' && choice.activity === activity
          return (
            <button
              key={activity}
              type="button"
              className="choice"
              aria-pressed={selected}
              onClick={() => onChoice({ kind: 'activity', activity })}
            >
              {ACTIVITY_NAME[activity]}{' '}
              {minutes !== undefined && <span className="choice-detail">{formatDuration(minutes)}</span>}
            </button>
          )
        })}
        <button
          type="button"
          className="choice"
          aria-pressed={choice.kind === 'custom'}
          onClick={() => pickCustom(customText, customName)}
        >
          Muu laite
        </button>
      </div>

      {choice.kind === 'custom' && (
        <div className="custom">
          <label htmlFor={`${ids}-name`}>Mikä laite?</label>
          <input
            id={`${ids}-name`}
            type="text"
            className="custom-name"
            maxLength={30}
            placeholder="esimerkiksi kuivausrumpu"
            value={customName}
            onChange={(e) => pickCustom(customText, e.target.value)}
          />
          <label htmlFor={`${ids}-minutes`}>Kesto minuutteina</label>
          <input
            id={`${ids}-minutes`}
            type="number"
            inputMode="numeric"
            min={15}
            max={MAX_MINUTES}
            step={15}
            value={customText}
            aria-invalid={customMinutes === null}
            aria-describedby={`${ids}-minutes-help`}
            onChange={(e) => pickCustom(e.target.value, customName)}
          />
          <p id={`${ids}-minutes-help`} className={customMinutes === null ? 'field-error' : 'field-help'}>
            Vartin tarkkuudella, esimerkiksi 45, 90 tai 150.
          </p>
        </div>
      )}

      {choice.kind === 'activity' && <Duration choice={choice} preset={presetMinutes[choice.activity]} onChoice={onChoice} />}

      <fieldset className="deadline">
        <legend>Valmis viimeistään</legend>
        {DEADLINES.map(({ value, label }) => (
          <label key={value} className="deadline-option">
            <input
              type="radio"
              name={`${ids}-deadline`}
              value={value}
              checked={deadline === value}
              onChange={() => onDeadline(value)}
            />
            {label}
          </label>
        ))}
      </fieldset>

      <Result {...props} />
      <OwnStart {...props} />
    </section>
  )
}

function Duration({
  choice,
  preset,
  onChoice,
}: {
  choice: Extract<Choice, { kind: 'activity' }>
  preset: number | undefined
  onChoice: (choice: Choice) => void
}) {
  const minutes = choice.minutes ?? preset
  if (minutes === undefined) return null
  const set = (next: number) => onChoice({ ...choice, minutes: next })

  return (
    <div className="duration" role="group" aria-label="Kesto">
      <span className="duration-label">Kesto</span>
      <button type="button" aria-label="Lyhennä 15 minuuttia" disabled={minutes <= STEP} onClick={() => set(minutes - STEP)}>
        −
      </button>
      <output>{formatDuration(minutes)}</output>
      <button type="button" aria-label="Pidennä 15 minuuttia" disabled={minutes >= MAX_MINUTES} onClick={() => set(minutes + STEP)}>
        +
      </button>
    </div>
  )
}

function OwnStart({ now, result, startAt, startOptions, onStartAt }: Props) {
  const id = useId()
  const chosen = startAt ? result?.chosen : undefined

  return (
    <div className="own-start">
      <label htmlFor={id}>Oma aloitusaika</label>
      <select id={id} value={startAt ?? ''} onChange={(e) => onStartAt(e.target.value || undefined)}>
        <option value="">Valitse aika</option>
        {startOptions.map((start) => (
          <option key={start} value={start}>
            {relativeDay(start, now)} klo {formatClock(start)}
          </option>
        ))}
      </select>
      {chosen && (
        <p className="own-start-cost" aria-live="polite">
          {chosenCost(chosen)}
        </p>
      )}
    </div>
  )
}

function chosenCost(run: NonNullable<Recommendation['chosen']>): string {
  const span = `Klo ${formatClock(run.start)}–${formatClock(run.end)}`
  const average = `keskihinta ${formatCents(run.average_price)} snt/kWh`
  if (run.estimated_cost_eur === null) return `${span} ${average}.`
  const cost = `${span} maksaa noin ${formatEuros(run.estimated_cost_eur)} (${average}).`
  const extra = run.extra_vs_cheapest_eur
  if (extra === null) return cost
  if (extra === 0) return `${cost} Yhtä edullinen kuin halvin aika.`
  const difference = formatEuros(Math.abs(extra))
  return `${cost} Se on ${difference} ${extra > 0 ? 'kalliimpi' : 'halvempi'} kuin yllä ehdotettu aika.`
}

function Result({ now, result, choice, failed, deadline }: Props) {
  if (failed) {
    return <p className="result notice">Suositusta ei saatu haettua. Yritä hetken päästä uudelleen.</p>
  }
  if (!result) {
    return <p className="result notice">Etsitään halvinta hetkeä…</p>
  }
  const window = result.window
  if (!window) {
    return (
      <p className="result notice">
        {deadline === 'today'
          ? 'Näin pitkä jakso ei enää ehdi valmiiksi tänään. Valitse toinen takaraja.'
          : 'Hintoja ei ole vielä tarpeeksi näin pitkälle jaksolle. Huomisen hinnat julkaistaan noin klo 14.'}
      </p>
    )
  }

  return (
    <div className="result" aria-live="polite">
      <p className="result-when">
        {start(deviceObject(result, choice))} {relativeDay(window.start, now)} klo&nbsp;
        {formatClock(window.start)}, valmis klo&nbsp;{formatClock(window.end)}.
      </p>
      <p className="result-detail">
        {window.estimated_cost_eur !== null && `Maksaa noin ${formatEuros(window.estimated_cost_eur)}. `}
        {saving(window)}
      </p>
    </div>
  )
}

function start(device: string | null): string {
  return device ? `Laita ${device} päälle` : 'Aloita'
}

function saving(window: NonNullable<Recommendation['window']>): string {
  const average = `Keskihinta ${formatCents(window.average_price)} snt/kWh.`
  const pct = window.savings_vs_now_percent
  if (pct === null) return average
  if (pct < 1) return `${average} Yhtä edullista kuin aloittaa heti, joten voit aloittaa nyt.`
  const euros = window.savings_vs_now_eur
  const amount = euros === null ? formatPercent(pct) : `noin ${formatEuros(euros)} (${formatPercent(pct)})`
  return `${average} Säästät ${amount} verrattuna siihen, että aloittaisit nyt.`
}

function parseMinutes(text: string): number | null {
  const minutes = Number(text)
  if (!Number.isInteger(minutes) || minutes < 15 || minutes > MAX_MINUTES || minutes % 15) return null
  return minutes
}

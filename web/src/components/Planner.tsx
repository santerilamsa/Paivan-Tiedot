import { useId, useState } from 'react'
import type { Activity, Choice, Recommendation } from '../api'
import { ACTIVITIES, ACTIVITY_NAME, deviceObject, formatDuration } from '../activities'
import { formatCents, formatClock, formatEuros, formatPercent, relativeDay } from '../format'
import type { Deadline } from '../time'

const DEADLINES: { value: Deadline; label: string }[] = [
  { value: 'morning', label: 'huomisaamuna klo 7' },
  { value: 'day', label: 'vuorokauden sisällä' },
  { value: 'none', label: 'ei rajaa' },
]

const MAX_MINUTES = 24 * 60

interface Props {
  now: Date
  choice: Choice
  onChoice: (choice: Choice) => void
  deadline: Deadline
  onDeadline: (deadline: Deadline) => void
  presetMinutes: Partial<Record<Activity, number>>
  result: Recommendation | undefined
  failed: boolean
}

export function Planner(props: Props) {
  const { choice, onChoice, deadline, onDeadline, presetMinutes } = props
  const ids = useId()
  const [customText, setCustomText] = useState('90')
  const [customName, setCustomName] = useState('')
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
    </section>
  )
}

function Result({ now, result, choice, failed }: Props) {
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
        Hintoja ei ole vielä tarpeeksi näin pitkälle jaksolle. Huomisen hinnat julkaistaan noin klo 14.
      </p>
    )
  }

  return (
    <div className="result" aria-live="polite">
      <p className="result-when">
        {start(deviceObject(result, choice))} {relativeDay(window.start, now)} klo&nbsp;
        {formatClock(window.start)}, valmis klo&nbsp;{formatClock(window.end)}.
      </p>
      <p className="result-detail">{saving(window)}</p>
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

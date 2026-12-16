"""The e-mail digest as plain Finnish text, built from the API's own JSON answers."""

from datetime import date, datetime, timedelta

from app.travel.advice import Mode

# From this hour on the digest looks ahead: tomorrow's prices are out around 14.
AFTERNOON = 14
NEWS_DAYS = 4

_WEEKDAYS = ["ma", "ti", "ke", "to", "pe", "la", "su"]
_DEVICES = {
    "laundry": "Pyykit",
    "dishwasher": "Astianpesukone",
    "oven": "Uuni",
    "sauna": "Sauna",
    "ev-charging": "Auton lataus",
}
_ROAD = {"normal": "normaali keli", "caution": "varo liukkautta", "slippery": "liukas keli"}
_VERDICTS = {"normal": "hyvä keli", "caution": "käy, mutta varo", "slippery": "ei kannata"}
_CONCERNS = {"slippery": "liukkaus", "cold": "pakkanen", "wind": "tuuli", "rain": "sade"}
_TRIPS = {"morning": "Menomatka", "evening": "Paluumatka"}
_MODES = {Mode.DRIVING: "Auto", Mode.CYCLING: "Pyörä", Mode.WALKING: "Kävely"}


def subject(now: datetime) -> str:
    part = "iltapäivän" if now.hour >= AFTERNOON else "aamun"
    return f"Päivän Tiedot: {part} kooste {_day(now.date())}"


def compose(
    now: datetime,
    recommendations: list[dict],
    road: dict | None,
    travel: dict[Mode, dict | None],
    forecast: dict | None,
    news: dict | None = None,
) -> str:
    """`now` is Oulu's local time. A None source is reported as missing, not left out."""
    sections = [
        _electricity(now, recommendations),
        _road(road),
        _travel(now, travel),
        _weather(now, forecast),
        # News is read in the morning only.
        *([_news(news)] if now.hour < AFTERNOON else []),
        "Hinnat sisältävät arvonlisäveron, mutta eivät siirtomaksua eivätkä marginaalia.\n"
        "Lähteet: spot-hinta.fi, Ilmatieteen laitos ja Fintraffic / digitraffic.fi (CC BY 4.0).",
    ]
    return "\n\n".join(sections) + "\n"


def _electricity(now: datetime, recommendations: list[dict]) -> str:
    until = "huomisen loppuun" if now.hour >= AFTERNOON else "tänään"
    lines = [f"SÄHKÖ, halvimmat ajat {until}"]
    for item in recommendations:
        name = _DEVICES[item["activity"]]
        window = item["window"]
        if window is None:
            lines.append(f"{name}: hintoja ei ole tarpeeksi")
            continue
        start = datetime.fromisoformat(window["start"])
        end = datetime.fromisoformat(window["end"])
        cost = window["estimated_cost_eur"]
        price = "" if cost is None else f", noin {_number(cost, 2)} €"
        lines.append(f"{name}: {_when(start, now)}–{end:%H.%M}{price}")
    if len(lines) == 1:
        lines.append("Hintoja ei saatu haettua.")
    return "\n".join(lines)


def _road(road: dict | None) -> str:
    if road is None:
        return "KELI\nKelitietoja ei saatu haettua."
    return f"KELI\nNyt ja lähitunteina: {_ROAD[road['level']]} (Vt 4)."


def _travel(now: datetime, travel: dict[Mode, dict | None]) -> str:
    """Grouped by trip, so the ways of getting there can be compared at a glance."""
    answers = {
        mode: {trip["name"]: trip for trip in answer["trips"]}
        for mode, answer in travel.items()
        if answer is not None
    }
    if not answers:
        return "MATKAT\nArvioita ei saatu."
    lines = ["MATKAT"]
    for name, title in _TRIPS.items():
        at = datetime.fromisoformat(next(iter(answers.values()))[name]["at"])
        lines.append(f"{title} {_when(at, now)}")
        for mode, label in _MODES.items():
            verdict = _verdict(answers[mode][name]) if mode in answers else "arviota ei saatu"
            lines.append(f"  {label}: {verdict}")
    return "\n".join(lines)


def _verdict(trip: dict) -> str:
    if trip["level"] is None:
        return "ei ennustetta"
    if trip["level"] == "normal" and not trip["road_known"]:
        return "sää on hyvä, liukkaudesta ei vielä tietoa"
    concerns = ", ".join(_CONCERNS[r["concern"]] for r in trip["reasons"])
    verdict = _VERDICTS[trip["level"]]
    return f"{verdict} ({concerns})" if concerns else verdict


def _weather(now: datetime, forecast: dict | None) -> str:
    day = now.date() + timedelta(days=1 if now.hour >= AFTERNOON else 0)
    title = "SÄÄ huomenna" if now.hour >= AFTERNOON else "SÄÄ tänään"
    hours = [
        h
        for h in (forecast or {}).get("hours", [])
        if datetime.fromisoformat(h["time"]).date() == day
    ]
    temperatures = [h["temperature_c"] for h in hours if h["temperature_c"] is not None]
    if not temperatures:
        return f"{title}\nEnnustetta ei saatu."
    text = f"Lämpötila {_number(min(temperatures), 0)}…{_number(max(temperatures), 0)} °C"
    wind = [h["wind_speed_ms"] for h in hours if h["wind_speed_ms"] is not None]
    if wind:
        text += f", tuuli enintään {_number(max(wind), 0)} m/s"
    rain = sum(h["precipitation_mm"] or 0 for h in hours)
    return f"{title}\n{text}, sadetta {_number(rain, 1)} mm."


def _news(news: dict | None) -> str:
    title = f"TEKOÄLYUUTISET (viim. {NEWS_DAYS} pv)"
    if news is None:
        return f"{title}\nUutisia ei saatu haettua."
    lines = [title]
    for number, item in enumerate(news["items"], 1):
        day = date.fromisoformat(item["date"])
        meta = f"{item['source']}, {day.day}.{day.month}."
        if item["points"]:
            meta += f", {item['points']} pistettä"
            if item["source"] != "Hacker News":
                meta += " Hacker Newsissä"
        lines.append(f"{number}. {item['title']}\n   {meta}\n   {item['url']}")
    if not news["items"]:
        lines.append("Uusia uutisia ei löytynyt.")
    if news["failed_sources"]:
        lines.append(f"Ei saatu haettua: {', '.join(news['failed_sources'])}.")
    return "\n".join(lines)


def _number(value: float, decimals: int) -> str:
    # Adding zero turns -0.0 into 0.0.
    return f"{round(value, decimals) + 0.0:.{decimals}f}".replace(".", ",").replace("-", "−")


def _day(day: date) -> str:
    return f"{_WEEKDAYS[day.weekday()]} {day.day}.{day.month}."


def _when(at: datetime, now: datetime) -> str:
    if at.date() == now.date():
        day = "tänään"
    elif at.date() == now.date() + timedelta(days=1):
        day = "huomenna"
    else:
        day = _day(at.date())
    return f"{day} klo {at:%H.%M}"

"""The e-mail digest as plain Finnish text, built from the API's own JSON answers."""

from datetime import date, datetime, timedelta

from app.travel.advice import Mode
from app.weather.clothing import DAY_END, DAY_START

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
_AMOUNTS = {
    "rain": "vesisadetta",
    "sleet": "räntää",
    "snow": "lumisadetta",
    "freezing": "jäätävää sadetta",
    None: "sadetta",
}
_FALLING = {"sleet": "räntäsade", "snow": "lumisade", "freezing": "jäätävä sade"}
_OUTFITS = {
    "summer": "kevyet kesävaatteet",
    "light": "pitkähihainen tai ohut takki",
    "midseason": "välikausitakki",
    "winter": "talvitakki, pipo ja hanskat",
    "warm_winter": "paksu talvitakki, kerrasto, pipo, kaulaliina ja hanskat",
    "arctic": "untuvatakki, kerrasto, paksut lapaset ja kasvot suojaan",
}
_EXTRAS = {
    "windproof": "tuulenpitävä päällimmäinen kerros",
    "rainwear": "sadevaate",
    "waterproof_shoes": "vedenpitävät kengät",
    "grip": "liukuesteet kenkiin",
}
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
    clothing: dict | None = None,
) -> str:
    """`now` is Oulu's local time. A None source is reported as missing, not left out."""
    sections = [
        _electricity(now, recommendations),
        _road(road),
        _travel(now, travel),
        _weather(now, forecast, clothing),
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
    words = _CONCERNS | {"rain": _FALLING.get(trip.get("precipitation_type"), "sade")}
    concerns = ", ".join(words[r["concern"]] for r in trip["reasons"])
    verdict = _VERDICTS[trip["level"]]
    return f"{verdict} ({concerns})" if concerns else verdict


def _weather(now: datetime, forecast: dict | None, clothing: dict | None) -> str:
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
    lines = [title, f"{text}, {_precipitation(hours)}."]
    lines += _clothing(clothing)
    lines += _hourly(hours)
    return "\n".join(lines)


def _precipitation(hours: list[dict]) -> str:
    """The day's amounts by kind, in millimetres of water."""
    totals: dict[str | None, float] = {}
    for hour in hours:
        kind = hour.get("precipitation_type")
        totals[kind] = totals.get(kind, 0) + (hour["precipitation_mm"] or 0)
    parts = [
        f"{word} {_number(totals[kind], 1)} mm"
        for kind, word in _AMOUNTS.items()
        if round(totals.get(kind, 0), 1) > 0
    ]
    return ", ".join(parts) or "poutaa"


def _clothing(clothing: dict | None) -> list[str]:
    if clothing is None or clothing["outfit"] is None:
        return ["Pukeutumissuositusta ei saatu."]
    low = _number(clothing["feels_like_min_c"], 0)
    high = _number(clothing["feels_like_max_c"], 0)
    lines = [
        f"Pukeutuminen klo {DAY_START:%H}–{DAY_END:%H} (tuntuu kuin {low}…{high} °C): "
        f"{_OUTFITS[clothing['outfit']]}."
    ]
    if clothing["extras"]:
        lines.append(f"Lisäksi: {', '.join(_EXTRAS[e] for e in clothing['extras'])}.")
    return lines


def _hourly(hours: list[dict]) -> list[str]:
    """The daytime hour by hour: how cold it feels and what falls."""
    lines = []
    for hour in hours:
        at = datetime.fromisoformat(hour["time"])
        felt = hour.get("feels_like_c")
        felt = hour["temperature_c"] if felt is None else felt
        if not DAY_START <= at.time() < DAY_END or felt is None:
            continue
        line = f"  klo {at:%H}  {_number(felt, 0)} °C"
        amount = hour["precipitation_mm"] or 0
        if round(amount, 1) > 0:
            line += f"  {_AMOUNTS[hour.get('precipitation_type')]} {_number(amount, 1)} mm"
        lines.append(line)
    return ["Tunneittain (tuntuu kuin):", *lines] if lines else []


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

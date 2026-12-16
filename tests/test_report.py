from datetime import datetime
from zoneinfo import ZoneInfo

from app.report.compose import compose, subject
from app.travel.advice import Mode

TZ = ZoneInfo("Europe/Helsinki")
LAUNDRY = {
    "activity": "laundry",
    "window": {
        "start": "2026-12-11T02:00:00+02:00",
        "end": "2026-12-11T03:00:00+02:00",
        "estimated_cost_eur": 0.05,
    },
}


def test_afternoon_digest_looks_ahead_to_tomorrow() -> None:
    now = datetime(2026, 12, 10, 16, 0, tzinfo=TZ)
    forecast = {
        "hours": [
            {
                "time": "2026-12-11T08:00:00+02:00",
                "temperature_c": -7.4,
                "wind_speed_ms": 4.2,
                "precipitation_mm": 0.3,
                "precipitation_type": "snow",
            }
        ]
    }

    text = compose(now, [LAUNDRY], {"level": "caution"}, {}, forecast)

    assert subject(now) == "Päivän Tiedot: iltapäivän kooste to 10.12."
    assert "Pyykit: huomenna klo 02.00–03.00, noin 0,05 €" in text
    assert "varo liukkautta" in text
    assert "SÄÄ huomenna\nLämpötila −7…−7 °C, tuuli enintään 4 m/s, lumisadetta 0,3 mm." in text


def test_missing_sources_are_said_out_loud() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)

    text = compose(now, [], None, {mode: None for mode in Mode}, None)

    assert "Hintoja ei saatu haettua." in text
    assert "Kelitietoja ei saatu haettua." in text
    assert "Ennustetta ei saatu." in text
    assert "MATKAT\nArvioita ei saatu." in text


NEWS = {
    "items": [
        {
            "title": "Model X",
            "source": "OpenAI",
            "url": "https://example.com/x",
            "date": "2026-12-09",
            "points": 312,
        }
    ],
    "failed_sources": ["Mistral AI"],
}


def test_morning_digest_lists_the_news() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)

    text = compose(now, [], None, {}, None, NEWS)

    assert (
        "TEKOÄLYUUTISET (viim. 4 pv)\n"
        "1. Model X\n"
        "   OpenAI, 9.12., 312 pistettä Hacker Newsissä\n"
        "   https://example.com/x\n"
        "Ei saatu haettua: Mistral AI."
    ) in text
    assert "Uutisia ei saatu haettua." in compose(now, [], None, {}, None, None)


def test_afternoon_digest_leaves_the_news_out() -> None:
    now = datetime(2026, 12, 10, 16, 0, tzinfo=TZ)

    assert "TEKOÄLYUUTISET" not in compose(now, [], None, {}, None, NEWS)


def _trips(level: str | None, *concerns: str, road_known: bool = True) -> dict:
    return {
        "trips": [
            {
                "name": name,
                "at": at,
                "level": level,
                "reasons": [{"concern": c, "level": level} for c in concerns],
                "road_known": road_known,
            }
            for name, at in (
                ("morning", "2026-12-11T08:00:00+02:00"),
                ("evening", "2026-12-10T16:00:00+02:00"),
            )
        ]
    }


def test_travel_modes_are_listed_under_each_trip() -> None:
    now = datetime(2026, 12, 10, 15, 53, tzinfo=TZ)
    travel = {
        Mode.DRIVING: _trips("normal"),
        Mode.CYCLING: _trips("slippery", "slippery", "wind"),
        Mode.WALKING: _trips("caution", "cold"),
    }

    text = compose(now, [], None, travel, None)

    modes = (
        "  Auto: hyvä keli\n"
        "  Pyörä: ei kannata (liukkaus, tuuli)\n"
        "  Kävely: käy, mutta varo (pakkanen)"
    )
    assert (
        f"MATKAT\nMenomatka huomenna klo 08.00\n{modes}\nPaluumatka tänään klo 16.00\n{modes}\n\n"
    ) in text


def test_one_missing_travel_mode_leaves_the_others() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)
    travel = {
        Mode.DRIVING: None,
        Mode.CYCLING: _trips("normal", road_known=False),
        Mode.WALKING: _trips(None),
    }

    text = compose(now, [], None, travel, None)

    assert (
        "  Auto: arviota ei saatu\n"
        "  Pyörä: sää on hyvä, liukkaudesta ei vielä tietoa\n"
        "  Kävely: ei ennustetta\n"
    ) in text


def _day_of(*kinds: tuple[str, float]) -> dict:
    return {
        "hours": [
            {
                "time": f"2026-12-10T{8 + i:02}:00:00+02:00",
                "temperature_c": 0.4,
                "wind_speed_ms": 4,
                "precipitation_mm": amount,
                "precipitation_type": kind,
            }
            for i, (kind, amount) in enumerate(kinds)
        ]
    }


def test_each_kind_of_precipitation_is_summed_apart() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)
    forecast = _day_of(("sleet", 0.4), ("snow", 0.5), ("snow", 0.7), ("rain", 0.0))

    text = compose(now, [], None, {}, forecast)

    assert "tuuli enintään 4 m/s, räntää 0,4 mm, lumisadetta 1,2 mm." in text
    assert "m/s, poutaa." in compose(now, [], None, {}, _day_of(("snow", 0.0)))


def test_clothing_advice_follows_the_weather() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)
    clothing = {
        "outfit": "winter",
        "extras": ["windproof", "waterproof_shoes"],
        "feels_like_min_c": -6.2,
        "feels_like_max_c": -1.0,
    }

    text = compose(now, [], None, {}, _day_of(("snow", 1.0)), clothing=clothing)

    assert (
        "Pukeutuminen klo 07–21 (tuntuu kuin −6…−1 °C): talvitakki, pipo ja hanskat.\n"
        "Lisäksi: tuulenpitävä päällimmäinen kerros, vedenpitävät kengät."
    ) in text
    assert "Pukeutumissuositusta ei saatu." in compose(now, [], None, {}, _day_of(("snow", 1.0)))


def test_travel_names_what_is_falling() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)
    trips = _trips("caution", "rain")
    for trip in trips["trips"]:
        trip["precipitation_type"] = "snow"

    text = compose(now, [], None, {Mode.CYCLING: trips}, None)

    assert "Pyörä: käy, mutta varo (lumisade)" in text


def test_the_daytime_is_listed_hour_by_hour() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)
    forecast = {
        "hours": [
            {
                "time": f"2026-12-10T{hour:02}:00:00+02:00",
                "temperature_c": -1,
                "feels_like_c": felt,
                "wind_speed_ms": 4,
                "precipitation_mm": amount,
                "precipitation_type": "snow",
            }
            for hour, felt, amount in ((6, -9, 0), (7, -5.4, 0), (8, None, 0.3), (21, -9, 0))
        ]
    }

    text = compose(now, [], None, {}, forecast)

    assert (
        "Tunneittain (tuntuu kuin):\n  klo 07  −5 °C\n  klo 08  −1 °C  lumisadetta 0,3 mm\n\n"
    ) in text

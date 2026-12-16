from datetime import datetime
from zoneinfo import ZoneInfo

from app.report.compose import compose, subject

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
            }
        ]
    }

    text = compose(now, [LAUNDRY], {"level": "caution"}, None, forecast)

    assert subject(now) == "Päivän Tiedot: iltapäivän kooste to 10.12."
    assert "Pyykit: huomenna klo 02.00–03.00, noin 0,05 €" in text
    assert "varo liukkautta" in text
    assert "SÄÄ huomenna\nLämpötila −7…−7 °C, tuuli enintään 4 m/s, sadetta 0,3 mm." in text


def test_missing_sources_are_said_out_loud() -> None:
    now = datetime(2026, 12, 10, 6, 40, tzinfo=TZ)

    text = compose(now, [], None, None, None)

    assert "Hintoja ei saatu haettua." in text
    assert "Kelitietoja ei saatu haettua." in text
    assert "Ennustetta ei saatu." in text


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

    text = compose(now, [], None, None, None, NEWS)

    assert (
        "TEKOÄLYUUTISET (viim. 4 pv)\n"
        "1. Model X\n"
        "   OpenAI, 9.12., 312 pistettä Hacker Newsissä\n"
        "   https://example.com/x\n"
        "Ei saatu haettua: Mistral AI."
    ) in text
    assert "Uutisia ei saatu haettua." in compose(now, [], None, None, None, None)


def test_afternoon_digest_leaves_the_news_out() -> None:
    now = datetime(2026, 12, 10, 16, 0, tzinfo=TZ)

    assert "TEKOÄLYUUTISET" not in compose(now, [], None, None, None, NEWS)

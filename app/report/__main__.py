"""Fetch everything once, then e-mail the digest: `python -m app.report [--dry-run]`.

Needs an empty or existing database with migrations applied; no running server.
"""

import argparse
import logging
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app import scheduler
from app.config import get_settings
from app.main import create_app
from app.report.compose import AFTERNOON, NEWS_DAYS, compose, subject
from app.report.mail import MailSettings, send
from app.travel.advice import Mode

log = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print instead of sending")
    args = parser.parse_args()
    # Fails before any fetching when the secrets are missing.
    mail = None if args.dry_run else MailSettings()

    settings = get_settings()
    scheduler.run_price_ingestion(settings)
    scheduler.run_forecast_ingestion(settings)
    scheduler.run_road_ingestion(settings)

    client = TestClient(create_app(settings))

    def get(path: str, **params: str | int):
        response = client.get(path, params=params)
        return response.json() if response.status_code == 200 else None

    now = datetime.now(ZoneInfo(settings.timezone))
    until = {}
    if now.hour < AFTERNOON:
        until["window_end"] = f"{now.date() + timedelta(days=1)}T00:00:00"
    recommendations = get("/recommendations", **until) or []
    news = None
    if now.hour < AFTERNOON:
        # The news is an extra: whatever goes wrong with it, the digest is still sent.
        try:
            news = get("/news", days=NEWS_DAYS, limit=5)
        except Exception:
            log.exception("Fetching the news failed")
    title = subject(now)
    day = now.date() + timedelta(days=1 if now.hour >= AFTERNOON else 0)
    body = compose(
        now,
        recommendations,
        get("/road/conditions"),
        {mode: get(f"/{mode}") for mode in Mode},
        get("/weather/forecast"),
        news,
        get("/weather/clothing", day=day.isoformat()),
    )

    if mail is None:
        sys.stdout.reconfigure(encoding="utf-8")
        print(title, body, sep="\n\n")
    else:
        send(mail, title, body)
        print("Digest sent.")
    # A mail without prices is still sent, but the run should show as failed.
    if all(r["window"] is None for r in recommendations):
        sys.exit("No electricity prices were available")


if __name__ == "__main__":
    main()

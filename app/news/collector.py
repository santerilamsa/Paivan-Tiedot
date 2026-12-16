"""All news sources, fetched at most once in a while and kept in memory."""

import time
from datetime import datetime, timedelta

import httpx

from app.config import Settings
from app.news.provider import (
    Article,
    FeedProvider,
    HackerNewsProvider,
    NewsProvider,
    fetch_all,
    make_news_client,
)

# The longest period the API offers; one fetch then serves every shorter one.
MAX_DAYS = 5
CACHE_SECONDS = 15 * 60


class NewsCollector:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._cached: tuple[float, list[Article], list[str]] | None = None

    def collect(self, now: datetime) -> tuple[list[Article], list[str]]:
        """Articles of the last MAX_DAYS days and the names of the sources that failed."""
        if self._cached and time.monotonic() - self._cached[0] < CACHE_SECONDS:
            return self._cached[1], self._cached[2]
        with make_news_client() as client:
            providers = self._providers(client)
            articles, failed = fetch_all(providers, now - timedelta(days=MAX_DAYS))
        # A total failure is not kept, so the next call tries again.
        if len(failed) < len(providers):
            self._cached = (time.monotonic(), articles, failed)
        return articles, failed

    def _providers(self, client: httpx.Client) -> list[NewsProvider]:
        s = self._settings
        feeds = {
            "OpenAI": s.openai_feed_url,
            "Google DeepMind": s.deepmind_feed_url,
            "Google AI": s.google_ai_feed_url,
            "Hugging Face": s.hugging_face_feed_url,
            "Mistral AI": s.mistral_feed_url,
        }
        return [
            *(FeedProvider(client, name, url) for name, url in feeds.items()),
            HackerNewsProvider(client, s.hacker_news_base_url),
        ]

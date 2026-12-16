"""AI news from publishers' own RSS feeds and the Hacker News search API.

Only the headline, link, date and Hacker News numbers are read, never article text.
"""

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Protocol
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

log = logging.getLogger(__name__)

HACKER_NEWS = "Hacker News"
# Stories below this are noise for a digest of five headlines.
_MIN_POINTS = 50
_AI_TITLE = re.compile(
    r"\b(ai|a\.i\.|agi|llms?|gpt(-?\w+)?|chatgpt|openai|anthropic|claude|gemini|deepmind|"
    r"mistral|llama|qwen|deepseek|copilot|machine learning|neural net\w*|language models?)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Article:
    """One mention of a piece of news by one source. `published` is aware UTC."""

    title: str
    url: str
    source: str
    published: datetime
    points: int = 0
    comments: int = 0


class NewsFetchError(Exception):
    pass


class NewsProvider(Protocol):
    name: str

    def fetch(self, since: datetime) -> list[Article]: ...


class FeedProvider:
    def __init__(self, client: httpx.Client, name: str, url: str) -> None:
        self._client = client
        self._url = url
        self.name = name

    def fetch(self, since: datetime) -> list[Article]:
        try:
            response = self._client.get(self._url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise NewsFetchError(f"{self.name} request failed: {exc}") from exc
        # A feed carries years of posts; the old ones are dropped right away.
        return [a for a in parse_feed(response.content, self.name) if a.published >= since]


class HackerNewsProvider:
    """Popular stories with an AI headline, from hn.algolia.com."""

    name = HACKER_NEWS

    def __init__(self, client: httpx.Client, base_url: str) -> None:
        self._client = client
        self._base_url = base_url

    def fetch(self, since: datetime) -> list[Article]:
        try:
            response = self._client.get(
                f"{self._base_url}/api/v1/search",
                params={
                    "tags": "story",
                    "numericFilters": f"created_at_i>{int(since.timestamp())},points>{_MIN_POINTS}",
                    "hitsPerPage": 1000,
                },
            )
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise NewsFetchError(f"{self.name} request failed: {exc}") from exc
        return parse_hacker_news(body)


def parse_feed(content: bytes, source: str) -> list[Article]:
    """Items of an RSS 2.0 feed. One without a title, web link or date is skipped."""
    try:
        root = fromstring(content)
    except (ParseError, DefusedXmlException) as exc:
        raise NewsFetchError(f"{source} sent an unreadable feed: {exc}") from exc
    if root.tag != "rss":
        raise NewsFetchError(f"{source} did not send an RSS feed")

    articles = []
    for item in root.iterfind("channel/item"):
        title = _one_line(item.findtext("title"))
        url = (item.findtext("link") or "").strip()
        published = _rfc822(item.findtext("pubDate"))
        if title and _is_web_link(url) and published:
            articles.append(Article(title, url, source, published))
    return articles


def parse_hacker_news(body: Any) -> list[Article]:
    try:
        articles = []
        for hit in body["hits"]:
            title = _one_line(hit["title"])
            # "Ask HN" is a question to the readers, not news.
            if title.startswith("Ask HN:") or not _AI_TITLE.search(title):
                continue
            url = (hit.get("url") or "").strip()
            if not _is_web_link(url):
                # A text post links to its own discussion.
                url = f"https://news.ycombinator.com/item?id={int(hit['objectID'])}"
            articles.append(
                Article(
                    title=title,
                    url=url,
                    source=HACKER_NEWS,
                    published=datetime.fromtimestamp(hit["created_at_i"], UTC),
                    points=int(hit.get("points") or 0),
                    comments=int(hit.get("num_comments") or 0),
                )
            )
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
        raise NewsFetchError(f"unexpected Hacker News data: {exc!r}") from exc
    return articles


def fetch_all(
    providers: Iterable[NewsProvider], since: datetime
) -> tuple[list[Article], list[str]]:
    """Articles from the sources that answered, and the names of those that did not."""
    articles: list[Article] = []
    failed = []
    for provider in providers:
        try:
            articles += provider.fetch(since)
        except NewsFetchError as exc:
            log.warning("%s", exc)
            failed.append(provider.name)
    return articles, failed


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split())


def _is_web_link(url: str) -> bool:
    return url.startswith(("https://", "http://")) and not any(c.isspace() for c in url)


def _rfc822(text: str | None) -> datetime | None:
    try:
        parsed = parsedate_to_datetime((text or "").strip())
    except (TypeError, ValueError):
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def make_news_client() -> httpx.Client:
    return httpx.Client(
        timeout=httpx.Timeout(10.0),
        headers={"User-Agent": "hetki/0.1"},
        follow_redirects=True,
    )

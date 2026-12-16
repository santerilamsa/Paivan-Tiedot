"""Which headlines are worth reading: a pure function of the fetched articles."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit

from app.news.provider import HACKER_NEWS, Article

# What one more source mentioning the same news is worth, in Hacker News points.
MENTION_BONUS = 200


@dataclass(frozen=True, slots=True)
class NewsItem:
    title: str
    url: str
    source: str
    published: datetime
    points: int
    comments: int
    mentions: int
    """How many different sources carry it."""

    @property
    def score(self) -> int:
        return self.points + self.comments + MENTION_BONUS * (self.mentions - 1)


def rank(articles: Iterable[Article], since: datetime, limit: int) -> list[NewsItem]:
    """The best `limit` news published at or after `since`, duplicates merged.

    Articles are the same news when they link to the same page or have the same headline.
    The order of the input does not matter.
    """
    # Publishers before Hacker News, so a merged item keeps the publisher's own headline.
    recent = sorted(
        (a for a in articles if a.published >= since),
        key=lambda a: (a.source == HACKER_NEWS, a.published, a.url, a.source, a.title),
    )
    items = [_merge(group) for group in _group(recent)]
    items.sort(key=lambda i: (-i.score, -i.published.timestamp(), i.url))
    return items[:limit]


def _group(articles: list[Article]) -> list[list[Article]]:
    groups: list[tuple[set[str], list[Article]]] = []
    for article in articles:
        keys = {_url_key(article.url), _title_key(article.title)}
        members: list[Article] = []
        remaining = []
        for group_keys, group in groups:
            if group_keys & keys:
                keys |= group_keys
                members += group
            else:
                remaining.append((group_keys, group))
        groups = [*remaining, (keys, [*members, article])]
    return [group for _, group in groups]


def _merge(group: list[Article]) -> NewsItem:
    first = min(group, key=lambda a: (a.source == HACKER_NEWS, a.published, a.url))
    return NewsItem(
        title=first.title,
        url=first.url,
        source=first.source,
        published=first.published,
        points=max(a.points for a in group),
        comments=max(a.comments for a in group),
        mentions=len({a.source for a in group}),
    )


def _url_key(url: str) -> str:
    """The same page whatever the scheme, "www.", trailing slash or tracking parameters."""
    parts = urlsplit(url)
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query) if not k.startswith("utm_")))
    return f"url:{parts.netloc.lower().removeprefix('www.')}{parts.path.rstrip('/')}?{query}"


def _title_key(title: str) -> str:
    return "title:" + "".join(c for c in title.casefold() if c.isalnum())

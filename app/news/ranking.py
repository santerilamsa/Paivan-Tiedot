"""Which headlines are worth reading: a pure function of the fetched articles."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit

from app.news.provider import HACKER_NEWS, Article

# What one more source mentioning the same news is worth, in Hacker News points.
MENTION_BONUS = 200
# Two places in five are kept for publishers' own announcements, which seldom have points.
PUBLISHER_SHARE = 2 / 5
# Feeds of one company take turns as one.
_SAME_HOUSE = {"Google AI": "Google", "Google DeepMind": "Google"}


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
    Publishers' feeds and Hacker News each have their share of the places; see `_pick`.
    The order of the input does not matter.
    """
    # Publishers before Hacker News, so a merged item keeps the publisher's own headline.
    recent = sorted(
        (a for a in articles if a.published >= since),
        key=lambda a: (a.source == HACKER_NEWS, a.published, a.url, a.source, a.title),
    )
    items = [_merge(group) for group in _group(recent)]
    items.sort(key=_order)
    return _pick(items, limit)


def _order(item: NewsItem) -> tuple[int, float, str]:
    return -item.score, -item.published.timestamp(), item.url


def _pick(items: list[NewsItem], limit: int) -> list[NewsItem]:
    """PUBLISHER_SHARE of the places to publishers, the rest to Hacker News. A side with
    too little news leaves its places to the other. `items` must be in rank order."""
    community = [i for i in items if i.source == HACKER_NEWS]
    # A merged item carries the publisher's name, so it counts as the publisher's here.
    publishers = _take_turns([i for i in items if i.source != HACKER_NEWS])
    reserved = min(round(limit * PUBLISHER_SHARE), len(publishers))
    from_community = community[: limit - reserved]
    from_publishers = publishers[: limit - len(from_community)]
    return sorted(from_publishers + from_community, key=_order)


def _take_turns(items: list[NewsItem]) -> list[NewsItem]:
    """Every publisher's best first, then every publisher's second best, and so on."""
    seen: Counter[str] = Counter()
    turns = []
    for item in items:
        house = _SAME_HOUSE.get(item.source, item.source)
        turns.append((seen[house], item))
        seen[house] += 1
    return [item for _, item in sorted(turns, key=lambda t: (t[0], _order(t[1])))]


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

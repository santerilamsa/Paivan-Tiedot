from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_now
from app.api.news import get_news_collector
from app.config import Settings
from app.main import create_app
from app.news.provider import (
    HACKER_NEWS,
    Article,
    FeedProvider,
    HackerNewsProvider,
    NewsFetchError,
    fetch_all,
    parse_feed,
    parse_hacker_news,
)
from app.news.ranking import rank

NOW = datetime(2026, 12, 16, 8, 0, tzinfo=UTC)
SINCE = NOW - timedelta(days=4)

FEED = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Blog</title>
<item><title><![CDATA[New  model
 released]]></title><link>https://example.com/model</link>
<description>Article text that must not be read.</description>
<pubDate>Tue, 15 Dec 2026 18:00:00 +0000</pubDate></item>
<item><title>Old post</title><link>https://example.com/old</link>
<pubDate>Mon, 01 Jun 2026 10:00:00 GMT</pubDate></item>
<item><title>No date</title><link>https://example.com/undated</link></item>
<item><title>Bad link</title><link>javascript:alert(1)</link>
<pubDate>Tue, 15 Dec 2026 18:00:00 +0000</pubDate></item>
</channel></rss>"""


def hit(title: str, url: str | None, object_id: str = "1") -> dict:
    return {
        "title": title,
        "url": url,
        "objectID": object_id,
        "created_at_i": int((NOW - timedelta(days=1)).timestamp()),
        "points": 120,
        "num_comments": 30,
    }


def article(
    title: str, url: str, source: str = "OpenAI", days_old: float = 1, **numbers: int
) -> Article:
    return Article(title, url, source, NOW - timedelta(days=days_old), **numbers)


def client_answering(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_feed_items_keep_headline_link_and_date_only() -> None:
    articles = parse_feed(FEED, "Blog")

    assert [a.title for a in articles] == ["New model released", "Old post"]
    assert articles[0] == Article(
        "New model released",
        "https://example.com/model",
        "Blog",
        datetime(2026, 12, 15, 18, 0, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    "content",
    [
        b"<html>Service unavailable",
        b"<html></html>",
        b'<!DOCTYPE r [<!ENTITY a "b">]><rss>&a;</rss>',
    ],
)
def test_unreadable_feed_is_an_error(content: bytes) -> None:
    with pytest.raises(NewsFetchError):
        parse_feed(content, "Blog")


def test_hacker_news_keeps_ai_headlines() -> None:
    body = {
        "hits": [
            hit("A new LLM benchmark", "https://example.com/llm"),
            hit("Show HN: A tiny Claude client", None, "42"),
            hit("Ask HN: Is Claude any good?", None, "43"),
            hit("Repairing a said-to-be dead radio", "https://example.com/radio"),
        ]
    }

    articles = parse_hacker_news(body)

    assert [(a.url, a.points, a.comments) for a in articles] == [
        ("https://example.com/llm", 120, 30),
        ("https://news.ycombinator.com/item?id=42", 120, 30),
    ]


@pytest.mark.parametrize("body", [{}, [], {"hits": [{"title": "AI"}]}])
def test_unexpected_hacker_news_data_is_an_error(body: object) -> None:
    with pytest.raises(NewsFetchError):
        parse_hacker_news(body)


def test_one_failing_source_leaves_the_others() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "down.example":
            return httpx.Response(503)
        if request.url.host == "slow.example":
            raise httpx.ConnectTimeout("timed out", request=request)
        return httpx.Response(200, content=FEED)

    client = client_answering(handler)
    providers = [
        FeedProvider(client, "Down", "https://down.example/rss"),
        FeedProvider(client, "Up", "https://up.example/rss"),
        HackerNewsProvider(client, "https://slow.example"),
    ]

    articles, failed = fetch_all(providers, SINCE)

    assert [a.source for a in articles] == ["Up"]
    assert failed == ["Down", HACKER_NEWS]


def test_hacker_news_asks_for_the_period() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url)
        return httpx.Response(200, json={"hits": []})

    HackerNewsProvider(client_answering(handler), "https://hn.example").fetch(SINCE)

    assert seen[0].path == "/api/v1/search"
    assert f"created_at_i>{int(SINCE.timestamp())}" in seen[0].params["numericFilters"]


def test_duplicates_are_merged_under_the_publisher() -> None:
    articles = [
        article(
            "Model X is out",
            "http://www.example.com/x/?utm_source=hn",
            HACKER_NEWS,
            points=300,
            comments=100,
        ),
        article("Introducing Model X", "https://example.com/x"),
        article("Introducing model X!", "https://mirror.example/x", "Hugging Face"),
    ]

    [item] = rank(articles, SINCE, 5)

    assert (item.title, item.url, item.source) == (
        "Introducing Model X",
        "https://example.com/x",
        "OpenAI",
    )
    assert (item.points, item.comments, item.mentions) == (300, 100, 3)


def test_order_is_points_then_mentions_then_freshness() -> None:
    articles = [
        article("Quiet, older", "https://a.example", days_old=2),
        article("Quiet, newer", "https://b.example", days_old=1),
        article("Popular", "https://c.example", HACKER_NEWS, points=500, comments=200),
        article("Twice", "https://d.example"),
        article("Twice", "https://d.example", "Mistral AI"),
        article("Modest", "https://e.example", HACKER_NEWS, points=90),
        article("Too old", "https://f.example", HACKER_NEWS, days_old=4.5, points=999),
    ]
    expected = ["Popular", "Twice", "Modest", "Quiet, newer", "Quiet, older"]

    assert [i.title for i in rank(articles, SINCE, 10)] == expected
    assert [i.title for i in rank(reversed(articles), SINCE, 10)] == expected
    assert [i.title for i in rank(articles, SINCE, 2)] == expected[:2]


def community(count: int) -> list[Article]:
    return [
        article(f"Story {n}", f"https://hn.example/{n}", HACKER_NEWS, points=600 - n)
        for n in range(count)
    ]


def announcements(source: str, count: int, days_old: float = 1) -> list[Article]:
    return [
        article(f"{source} {n}", f"https://{n}.example/{source}", source, days_old + n / 100)
        for n in range(count)
    ]


def sources(items: list) -> list[str]:
    return [i.source for i in items]


def test_publishers_get_two_places_of_five_from_different_sources() -> None:
    articles = community(10) + announcements("OpenAI", 4) + announcements("Mistral AI", 1, 2)

    items = rank(articles, SINCE, 5)

    assert [i.title for i in items] == ["Story 0", "Story 1", "Story 2", "OpenAI 0", "Mistral AI 0"]
    assert rank(reversed(articles), SINCE, 5) == items


def test_the_two_google_feeds_take_one_turn_together() -> None:
    articles = (
        community(10)
        + announcements("Google AI", 1)
        + announcements("Google DeepMind", 1)
        + announcements("Mistral AI", 1, days_old=2)
    )

    items = rank(articles, SINCE, 5)

    assert sources(items)[3:] == ["Google AI", "Mistral AI"]


def test_one_publisher_takes_both_places_when_it_is_the_only_one() -> None:
    items = rank(community(10) + announcements("OpenAI", 4), SINCE, 5)

    assert sources(items) == [HACKER_NEWS] * 3 + ["OpenAI"] * 2


@pytest.mark.parametrize(("stories", "posts"), [(10, 0), (10, 1), (0, 8), (1, 8), (2, 1)])
def test_a_short_side_leaves_its_places_to_the_other(stories: int, posts: int) -> None:
    items = rank(community(stories) + announcements("OpenAI", posts), SINCE, 5)

    assert len(items) == min(5, stories + posts)
    assert sources(items).count("OpenAI") == min(posts, max(2, 5 - stories))


def test_an_announcement_discussed_on_hacker_news_is_listed_once() -> None:
    articles = community(10) + announcements("OpenAI", 1)
    articles.append(article("Look at this", "https://0.example/OpenAI", HACKER_NEWS, points=900))

    items = rank(articles, SINCE, 5)

    assert [i.url for i in items].count("https://0.example/OpenAI") == 1
    assert (items[0].title, items[0].source, items[0].points) == ("OpenAI 0", "OpenAI", 900)


class StubCollector:
    def __init__(self) -> None:
        self.articles = [
            article("Three days old", "https://a.example", days_old=3.5),
            article("Fresh", "https://b.example", HACKER_NEWS, days_old=0.5, points=80),
        ]
        self.failed: list[str] = []

    def collect(self, now: datetime) -> tuple[list[Article], list[str]]:
        return self.articles, self.failed


@pytest.fixture
def stub() -> StubCollector:
    return StubCollector()


@pytest.fixture
def news_client(stub: StubCollector) -> Iterator[TestClient]:
    # No database: the news route does not use one.
    app = create_app(Settings(scheduler_enabled=False))
    app.dependency_overrides[get_news_collector] = lambda: stub
    app.dependency_overrides[get_now] = lambda: NOW
    with TestClient(app) as test_client:
        yield test_client


def test_news_route(news_client: TestClient) -> None:
    body = news_client.get("/news").json()

    assert body["days"] == 4
    assert body["failed_sources"] == []
    assert body["items"][0] == {
        "title": "Fresh",
        "source": HACKER_NEWS,
        "url": "https://b.example",
        "date": "2026-12-15",
        "points": 80,
    }
    assert len(body["items"]) == 2
    assert len(news_client.get("/news", params={"days": 3}).json()["items"]) == 1
    assert len(news_client.get("/news", params={"limit": 1}).json()["items"]) == 1


@pytest.mark.parametrize("params", [{"days": 2}, {"days": 6}, {"limit": 0}, {"limit": 21}])
def test_news_route_validates(news_client: TestClient, params: dict) -> None:
    assert news_client.get("/news", params=params).status_code == 422


def test_news_route_says_when_no_source_answers(
    news_client: TestClient, stub: StubCollector
) -> None:
    stub.articles, stub.failed = [], ["OpenAI", HACKER_NEWS]

    assert news_client.get("/news").status_code == 503

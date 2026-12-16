from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.deps import NowDep, TimezoneDep
from app.api.schemas import NewsItemOut, NewsOut
from app.news.collector import MAX_DAYS, NewsCollector
from app.news.ranking import rank

router = APIRouter(tags=["news"])


def get_news_collector(request: Request) -> NewsCollector:
    return request.app.state.news


@router.get("/news", response_model=NewsOut)
def news(
    collector: Annotated[NewsCollector, Depends(get_news_collector)],
    tz: TimezoneDep,
    now: NowDep,
    days: Annotated[int, Query(ge=3, le=MAX_DAYS)] = 4,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> NewsOut:
    """The most interesting AI news of the last few days: headlines and links only."""
    articles, failed = collector.collect(now)
    items = rank(articles, now - timedelta(days=days), limit)
    if failed and not articles:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No news source answered")
    return NewsOut(
        days=days,
        failed_sources=failed,
        items=[
            NewsItemOut(
                title=i.title,
                source=i.source,
                url=i.url,
                date=i.published.astimezone(tz).date(),
                points=i.points,
            )
            for i in items
        ],
    )

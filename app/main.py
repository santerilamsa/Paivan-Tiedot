import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import cycling, news, prices, recommendations, road, weather
from app.config import Settings, get_settings
from app.news.collector import NewsCollector
from app.scheduler import build_scheduler


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        scheduler = build_scheduler(settings) if settings.scheduler_enabled else None
        if scheduler:
            scheduler.start()
        yield
        if scheduler:
            scheduler.shutdown(wait=False)

    app = FastAPI(title="Hetki", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.news = NewsCollector(settings)
    app.include_router(prices.router)
    app.include_router(recommendations.router)
    app.include_router(weather.router)
    app.include_router(road.router)
    app.include_router(cycling.router)
    app.include_router(news.router)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.env}

    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
app = create_app()

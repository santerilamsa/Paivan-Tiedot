from fastapi import FastAPI

from app.config import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title="Hetki", version="0.1.0")

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "env": get_settings().env}

    return app


app = create_app()

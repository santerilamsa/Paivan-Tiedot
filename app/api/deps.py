from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_session_factory


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_session() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


def get_now() -> datetime:
    return datetime.now(UTC)


def get_timezone(settings: Annotated[Settings, Depends(get_settings)]) -> ZoneInfo:
    return ZoneInfo(settings.timezone)


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
NowDep = Annotated[datetime, Depends(get_now)]
TimezoneDep = Annotated[ZoneInfo, Depends(get_timezone)]

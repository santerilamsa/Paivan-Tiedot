from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HETKI_")

    env: str = "dev"
    timezone: str = "Europe/Helsinki"
    database_url: str = "postgresql+psycopg://hetki:hetki@localhost:5432/hetki"

    scheduler_enabled: bool = False
    price_area: str = "FI"
    spot_hinta_base_url: str = "https://api.spot-hinta.fi"

    weather_place: str = "Oulu"
    fmi_base_url: str = "https://opendata.fmi.fi"
    # Oulu airport: the city's station with a full 1991–2020 normal series.
    climate_station: int = 101786
    climate_station_name: str = "Oulun lentoasema"


@lru_cache
def get_settings() -> Settings:
    return Settings()

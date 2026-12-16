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

    digitraffic_base_url: str = "https://tie.digitraffic.fi"
    # Road 4 at Lintula, central Oulu; it measures friction as well as temperatures.
    road_station: int = 12069
    road_station_name: str = "Tie 4, Lintula"
    road_section: str = "00004_401_000_0"
    road_section_name: str = "Vt 4 Oulu–Haukipudas"

    openai_feed_url: str = "https://openai.com/news/rss.xml"
    deepmind_feed_url: str = "https://deepmind.google/blog/rss.xml"
    google_ai_feed_url: str = "https://blog.google/technology/ai/rss/"
    hugging_face_feed_url: str = "https://huggingface.co/blog/feed.xml"
    mistral_feed_url: str = "https://mistral.ai/news/rss"
    hacker_news_base_url: str = "https://hn.algolia.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()

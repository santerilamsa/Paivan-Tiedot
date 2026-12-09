from datetime import timedelta
from decimal import Decimal
from enum import StrEnum


class Activity(StrEnum):
    LAUNDRY = "laundry"
    SAUNA = "sauna"
    EV_CHARGING = "ev-charging"

    @property
    def duration(self) -> timedelta:
        return _PROFILES[self][0]

    @property
    def power_kw(self) -> Decimal:
        """Rough average power draw, used to turn prices into euros."""
        return _PROFILES[self][1]


_PROFILES = {
    Activity.LAUNDRY: (timedelta(hours=1), Decimal("1.0")),
    Activity.SAUNA: (timedelta(hours=2), Decimal("6.0")),
    Activity.EV_CHARGING: (timedelta(hours=4), Decimal("11.0")),
}

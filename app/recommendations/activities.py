from datetime import timedelta
from enum import StrEnum


class Activity(StrEnum):
    LAUNDRY = "laundry"
    SAUNA = "sauna"
    EV_CHARGING = "ev-charging"

    @property
    def duration(self) -> timedelta:
        return _DURATIONS[self]


_DURATIONS = {
    Activity.LAUNDRY: timedelta(hours=1),
    Activity.SAUNA: timedelta(hours=2),
    Activity.EV_CHARGING: timedelta(hours=4),
}

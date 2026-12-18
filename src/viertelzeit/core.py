from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


def minute_key(moment: datetime) -> tuple[int, int, int, int, int]:
    return (
        moment.year,
        moment.month,
        moment.day,
        moment.hour,
        moment.minute,
    )


def format_clock(moment: datetime) -> str:
    return moment.strftime("%H:%M:%S")


def format_announcement(moment: datetime) -> str:
    return f"Es ist {moment:%H:%M}."


def next_announcement(moment: datetime) -> datetime:
    minutes_until = 15 - moment.minute % 15
    return (moment.replace(second=0, microsecond=0) + timedelta(minutes=minutes_until))


@dataclass
class QuarterHourClock:
    last_minute: tuple[int, int, int, int, int]

    @classmethod
    def starting_at(cls, moment: datetime) -> QuarterHourClock:
        return cls(minute_key(moment))

    def update(self, moment: datetime) -> bool:
        current_minute = minute_key(moment)
        minute_changed = current_minute != self.last_minute
        self.last_minute = current_minute
        return minute_changed and moment.minute % 15 == 0

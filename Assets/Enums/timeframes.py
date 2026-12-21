from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from datetime import datetime, timedelta
from enum import StrEnum

class TimeFrame(StrEnum):
    M1 = "M1"
    M15 = "M15"
    M30 = "M30"

    H1 = "H1"
    H4 = "H4"

    D1 = "D1"
    W1 = "W1"

    def get_above(
            self,
            start_inclusive: bool = False,
    ) -> tuple[TimeFrame, ...]:
        """Return higher timeframes, nearest first."""
        if not isinstance(start_inclusive, bool):
            raise TypeError("start_inclusive must be a bool.")

        timeframes = tuple(type(self))
        index = timeframes.index(self)
        start = index if start_inclusive else index + 1

        return timeframes[start:]

    def get_below(
            self,
            end_inclusive: bool = False,
    ) -> tuple[TimeFrame, ...]:
        """Return lower timeframes, lowest first."""
        if not isinstance(end_inclusive, bool):
            raise TypeError("end_inclusive must be a bool.")

        timeframes = tuple(type(self))
        index = timeframes.index(self)
        end = index + 1 if end_inclusive else index

        return timeframes[:end]

    def get_m1_time_range(
            self,
            start_time: datetime,
    ) -> tuple[datetime, datetime]:
        """Return the first and last M1 timestamps in this timeframe."""
        if not isinstance(start_time, datetime):
            raise TypeError("start_time must be a datetime.")

        duration = _M1_DURATIONS[self]
        end_time = start_time + duration - timedelta(minutes=1)
        return start_time, end_time

    def get_next_candle_time(self, candle_time: datetime) -> datetime:
        """Return the opening time of the next candle."""
        if not isinstance(candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")

        return candle_time + self.delta

    def get_previous_candle_time(self, candle_time: datetime) -> datetime:
        """Return the opening time of the previous candle."""
        if not isinstance(candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")

        return candle_time - self.delta

    def get_child_times(
            self,
            start_time: datetime,
            timeframe: TimeFrame,
    ) -> tuple[datetime, ...]:
        """Return the start times of all requested candles inside this candle."""
        if not isinstance(start_time, datetime):
            raise TypeError("start_time must be a datetime.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

        source_duration = self.delta
        candle_duration = timeframe.delta

        if candle_duration > source_duration:
            raise ValueError(
                f"{timeframe.value} is higher than {self.value}."
            )

        if source_duration % candle_duration != timedelta(0):
            raise ValueError(
                f"{timeframe.value} does not fit evenly inside {self.value}."
            )

        candle_count = source_duration // candle_duration

        return tuple(
            start_time + index * candle_duration
            for index in range(candle_count)
        )

    def get_parent_time(
            self,
            candle_time: datetime,
            parent_timeframe: TimeFrame,
            parent_times: Sequence[datetime],
    ) -> datetime:
        """Return the actual parent candle open containing this candle time.

        parent_times must be sorted in ascending order and contain actual
        parent candle open times.
        """
        if not isinstance(candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")
        if not isinstance(parent_timeframe, TimeFrame):
            raise TypeError("parent_timeframe must be a TimeFrame.")
        if parent_timeframe.delta < self.delta:
            raise ValueError(
                f"{parent_timeframe.value} is lower than {self.value}."
            )
        if parent_timeframe.delta % self.delta != timedelta(0):
            raise ValueError(
                f"{self.value} does not fit evenly inside "
                f"{parent_timeframe.value}."
            )
        if not parent_times:
            raise ValueError("parent_times cannot be empty.")

        try:
            index = bisect_right(parent_times, candle_time) - 1
        except TypeError as exc:
            raise ValueError(
                "candle_time and parent_times must use comparable timestamps."
            ) from exc

        if index < 0:
            raise LookupError(
                f"No {parent_timeframe.value} candle starts at or before "
                f"{candle_time}."
            )

        parent_time = parent_times[index]
        if candle_time >= parent_time + parent_timeframe.delta:
            x1,x2=min(parent_times),max(parent_times)
            raise LookupError(
                f"No {parent_timeframe.value} candle contains {candle_time}.match parent={parent_time} range ={x1.isoformat(),'->',x2.isoformat()}"
            )

        return parent_time

    @property
    def is_m1(self) -> bool:
        return self is TimeFrame.M1


    @property
    def is_m15(self) -> bool:
        return self is TimeFrame.M15

    @property
    def is_m30(self) -> bool:
        return self is TimeFrame.M30

    @property
    def is_h1(self) -> bool:
        return self is TimeFrame.H1

    @property
    def is_h4(self) -> bool:
        return self is TimeFrame.H4

    @property
    def is_d1(self) -> bool:
        return self is TimeFrame.D1

    @property
    def is_w1(self) -> bool:
        return self is TimeFrame.W1

    @property
    def delta(self) -> timedelta:
        return _M1_DURATIONS[self]





_M1_DURATIONS: dict[TimeFrame, timedelta] = {
    TimeFrame.M1: timedelta(minutes=1),
    TimeFrame.M15: timedelta(minutes=15),
    TimeFrame.M30: timedelta(minutes=30),
    TimeFrame.H1: timedelta(hours=1),
    TimeFrame.H4: timedelta(hours=4),
    TimeFrame.D1: timedelta(days=1),
    TimeFrame.W1: timedelta(weeks=1),
}

# Quick access

M1 = TimeFrame.M1
M15 = TimeFrame.M15
M30 = TimeFrame.M30

H1 = TimeFrame.H1
H4 = TimeFrame.H4

D1 = TimeFrame.D1
W1 = TimeFrame.W1

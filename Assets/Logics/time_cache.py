from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from Assets.Data.Helpers.time_cache import TimeFrameCursorDB
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame


@dataclass(frozen=True, slots=True)
class TimeCache:
    symbol: Symbol
    timeframe: TimeFrame
    last_time: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, Symbol) or self.symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(self.timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(self.last_time, datetime):
            raise TypeError("last_time must be a datetime.")
        if self.last_time.tzinfo is None or self.last_time.utcoffset() is None:
            raise ValueError("last_time must be timezone-aware.")

    @property
    def next_time(self) -> datetime:
        """Return the nominal next bar-open time after last_time."""
        _, last_m1_time = self.timeframe.get_m1_time_range(self.last_time)
        return last_m1_time + timedelta(minutes=1)

    def has_new_closed_bar(self, observed_time: datetime) -> bool:
        """Check whether MT5 reports a closed bar at or beyond next_time."""
        if not isinstance(observed_time, datetime):
            raise TypeError("observed_time must be a datetime.")
        if (
            observed_time.tzinfo is None
            or observed_time.utcoffset() is None
        ):
            raise ValueError("observed_time must be timezone-aware.")

        try:
            return observed_time >= self.next_time
        except TypeError as exc:
            raise ValueError("Candle timestamps must be comparable.") from exc

    def save(self) -> TimeCache:
        TimeFrameCursorDB.save(
            symbol=self.symbol,
            timeframe=self.timeframe,
            last_time=self.last_time,
        )
        return self

    @classmethod
    def get(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
    ) -> TimeCache | None:
        last_time = TimeFrameCursorDB.get(symbol, timeframe)
        if last_time is None:
            return None

        return cls(
            symbol=symbol,
            timeframe=timeframe,
            last_time=last_time,
        )

    @classmethod
    def get_all(
        cls,
        symbol: Symbol | None = None,
        timeframe: TimeFrame | None = None,
    ) -> list[TimeCache]:
        return [
            cls(
                symbol=record_symbol,
                timeframe=record_timeframe,
                last_time=last_time,
            )
            for record_symbol, record_timeframe, last_time
            in TimeFrameCursorDB.get_all(symbol, timeframe)
        ]

    @classmethod
    def delete(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
    ) -> None:
        TimeFrameCursorDB.delete(symbol, timeframe)

    @classmethod
    def init_db(cls) -> None:
        TimeFrameCursorDB.init_db()
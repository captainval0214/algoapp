from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from math import isfinite

from Assets.Enums.general import Pivot
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame





@dataclass(kw_only=True, slots=True,frozen=True)
class PrevCandleEvent:
    """An M1 sweep of a completed candle's high or low (Pivot)."""

    symbol: Symbol
    timeframe: TimeFrame
    time: datetime
    pivot: Pivot #High or Low
    level: float
    candle_time: datetime
    is_respected: bool|None = None

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, Symbol) or self.symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(self.timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(self.pivot, Pivot):
            raise TypeError("pivot must be a Pivot.")

        for name, value in (
            ("timeframe_time", self.time),
            ("candle_time", self.candle_time),
        ):
            if not isinstance(value, datetime):
                raise TypeError(f"{name} must be a datetime.")
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{name} must be timezone-aware.")

        try:
            if self.candle_time <= self.time:
                raise ValueError("candle_time must follow timeframe_time.")
        except TypeError as exc:
            raise ValueError("Event timestamps must be comparable.") from exc

        if isinstance(self.level, bool) or not isinstance(
            self.level, (int, float)
        ):
            raise TypeError("level_price must be a number.")
        if not isfinite(self.level):
            raise ValueError("level_price must be finite.")

        #
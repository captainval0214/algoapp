from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import ceil, isfinite

from Assets.Enums.general import Direction
from Assets.Enums.poi import POIType
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame


@dataclass(frozen=True, slots=True)
class POIModel:
    """Shared validated POI value and geometry properties."""
    type: POIType
    symbol: Symbol
    timeframe: TimeFrame
    start_time: datetime
    end_time: datetime
    high_price: float | int
    low_price: float | int
    open_price: float | int | None = None
    close_price: float | int | None = None
    trend: Direction = Direction.NONE
    id: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.type, POIType): raise TypeError("type must be a POIType.")
        if not isinstance(self.symbol, Symbol): raise TypeError("symbol must be a Symbol.")
        if self.symbol is Symbol.NONE: raise ValueError("symbol must be tradable.")
        if not isinstance(self.timeframe, TimeFrame): raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(self.start_time, datetime) or not isinstance(self.end_time, datetime):
            raise TypeError("start_time and end_time must be datetimes.")
        aware_start = self.start_time.tzinfo is not None and self.start_time.utcoffset() is not None
        aware_end = self.end_time.tzinfo is not None and self.end_time.utcoffset() is not None
        if aware_start != aware_end: raise ValueError("start_time and end_time must both be aware or naive.")
        if self.start_time > self.end_time: raise ValueError("start_time cannot be after end_time.")
        self._validate_price("high_price", self.high_price)
        self._validate_price("low_price", self.low_price)
        if self.high_price < self.low_price: raise ValueError("high_price cannot be lower than low_price.")
        if self.low_price < 0: raise ValueError("low_price cannot be negative.")
        if (self.open_price is None) != (self.close_price is None):
            raise ValueError("open_price and close_price must either both be set or both be None.")
        if self.open_price is not None:
            self._validate_price("open_price", self.open_price)
            self._validate_price("close_price", self.close_price)
            if not self.low_price <= self.open_price <= self.high_price:
                raise ValueError("open_price must be between low_price and high_price.")
            if not self.type.is_ob and not self.low_price <= self.close_price <= self.high_price:
                raise ValueError("close_price must be between low_price and high_price.")
        if not isinstance(self.trend, Direction): raise TypeError("trend must be a Direction.")
        if self.id is not None and (isinstance(self.id, bool) or not isinstance(self.id, int) or self.id <= 0):
            raise ValueError("id must be a positive integer or None.")

    @staticmethod
    def _validate_price(name: str, price: float | int | None) -> None:
        if price is None or isinstance(price, bool) or not isinstance(price, (int, float)):
            raise TypeError(f"{name} must be a number.")
        if not isfinite(price): raise ValueError(f"{name} must be finite.")

    @property
    def timestamp(self) -> datetime:
        return self.start_time if self.type.is_demand or self.type.is_supply else self.end_time

    def time_b4_mitigation(self) -> datetime:
        return self.end_time

    @property
    def span(self) -> int:
        start, end = self.start_time, self.end_time
        aware = start.tzinfo is not None and start.utcoffset() is not None
        if aware: start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        elapsed = end - start
        if elapsed < timedelta(0): return 0
        first_m1, last_m1 = self.timeframe.get_m1_time_range(self.start_time)
        duration = last_m1 - first_m1 + timedelta(minutes=1)
        return max(0, ceil(elapsed / duration) - 1)

    @property
    def move_direction(self) -> Direction:
        if self.is_level:
            if self.type.is_bsl: return Direction.BEARISH
            if self.type.is_ssl: return Direction.BULLISH
            raise ValueError(f"Unclassified level POI: {self.type.value}")
        if self.is_zone and self.trend in (Direction.BULLISH, Direction.BEARISH): return self.trend
        raise ValueError(f"Zone POI has no directional trend: {self.type.value}")

    @property
    def is_bullish(self) -> bool: return self.trend.is_bullish

    @property
    def is_bearish(self) -> bool: return self.trend.is_bearish

    @property
    def time(self) -> datetime: return self.start_time if self.type.is_ob else self.end_time

    @property
    def midpoint(self) -> float: return (self.high_price + self.low_price) / 2

    @property
    def is_level(self) -> bool: return self.type.is_ssl or self.type.is_bsl

    @property
    def is_zone(self) -> bool: return not self.is_level

    @property
    def size(self) -> float: return self.high_price - self.low_price

    @property
    def is_mitigated(self) -> bool:
        from Assets.Data.Helpers.poi_mitigation import POIMitigationDB

        if self.id is None:
            raise ValueError("Cannot check mitigation status for an unsaved POI.")

        return POIMitigationDB.is_mitigated(self.id)

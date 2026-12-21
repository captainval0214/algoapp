from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame


@dataclass(frozen=True, slots=True)
class Liquidity:
    index: int
    time: datetime
    mitigated: tuple[POIMitigation, ...]


@dataclass( slots=True,kw_only=True)
class POIMitigation:
    poi_id: int
    symbol: Symbol
    poi_type: POIType
    poi_tf: TimeFrame
    candle_time: datetime
    is_respected: bool | None=None

    def __post_init__(self) -> None:
        if isinstance(self.poi_id, bool) or not isinstance(self.poi_id, int):
            raise TypeError("poi_id must be an integer.")
        if self.poi_id <= 0:
            raise ValueError("poi_id must be positive.")

        if not isinstance(self.symbol, Symbol) or self.symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")

        if not isinstance(self.poi_type, POIType):
            raise TypeError("poi_type must be a POIType.")
        if self.poi_type.is_swing:
            raise ValueError("POIType.SWING is a selector and cannot be stored.")

        if not isinstance(self.poi_tf, TimeFrame):
            raise TypeError("poi_timeframe must be a TimeFrame.")

        if not isinstance(self.candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

from Assets.Data.Helpers.candle_closure import CandleClosureDB
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Models.candle_closure import CandleInteraction


@dataclass(frozen=True, slots=True)
class CandleClosure:
    """Persisted candle shape, interaction ID, group, and measurements."""

    id: int | None
    symbol: Symbol
    timeframe: TimeFrame
    time: datetime
    geometry_id: str
    interaction_id: str

    group: str = "others"
    previous_range: float | None = None
    high_vs_previous_high: float | None = None
    low_vs_previous_low: float | None = None
    close_vs_previous_high: float | None = None
    close_vs_previous_low: float | None = None
    open_vs_previous_high: float | None = None
    open_vs_previous_low: float | None = None

    def __post_init__(self) -> None:
        if self.id is not None:
            if isinstance(self.id, bool) or not isinstance(self.id, int):
                raise TypeError("id must be an integer or None.")
            if self.id <= 0:
                raise ValueError("id must be positive.")

        if not isinstance(self.symbol, Symbol) or self.symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(self.timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(self.time, datetime):
            raise TypeError("time must be a datetime.")
        if not isinstance(self.geometry_id, str) or not self.geometry_id:
            raise ValueError("geometry_id must be a non-empty string.")

        # Parse here to validate and canonicalize legacy IDs.
        interaction = CandleInteraction.get_by_id(self.interaction_id)
        if interaction.id != self.interaction_id:
            object.__setattr__(self, "interaction_id", interaction.id)

        if not isinstance(self.group, str) or not self.group.strip():
            raise ValueError("group must be a non-empty string.")

        numeric_fields = (
            self.previous_range,
            self.high_vs_previous_high,
            self.low_vs_previous_low,
            self.close_vs_previous_high,
            self.close_vs_previous_low,
            self.open_vs_previous_high,
            self.open_vs_previous_low,
        )
        for value in numeric_fields:
            if value is not None and (
                    isinstance(value, bool)
                    or not isinstance(value, (float, int))
                    or not isfinite(value)
            ):
                raise ValueError("Measurement values must be finite numbers or None.")

    @property
    def interaction(self) -> CandleInteraction:
        """Return the stored categorical interaction represented by its ID."""
        return CandleInteraction.get_by_id(self.interaction_id)

    @property
    def direction(self) -> Direction:
        """Read candle direction from the B/S prefix in its geometry ID."""
        prefix, separator, _ = self.geometry_id.partition("-")
        if not separator:
            return Direction.NONE
        if prefix == "B":
            return Direction.BULLISH
        if prefix == "S":
            return Direction.BEARISH
        return Direction.NONE

    def get_direction(self, direction: Direction | None = None) -> Direction:
        if self.direction.is_none:
            return direction
        else:
            return self.direction

    @classmethod
    def save_many(cls, closures: Sequence[CandleClosure]) -> int:
        return CandleClosureDB.save_many(closures)

    @classmethod
    def get(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            time: datetime,
    ) -> CandleClosure | None:
        return CandleClosureDB.get(symbol, timeframe, time)

    @classmethod
    def get_last(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
    ) -> CandleClosure | None:
        return CandleClosureDB.get_last(symbol, timeframe)

    @classmethod
    def get_all(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
            start_date: datetime | None = None,
            end_date: datetime | None = None,
            group: tuple[str, ...] | None = None,
    ) -> list[CandleClosure]:
        return CandleClosureDB.get_all(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            group=group,
        )

    @classmethod
    def get_all_interaction_ids(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
            start_date: datetime | None = None,
            end_date: datetime | None = None,
    ) -> list[str]:
        return CandleClosureDB.get_all_interaction_ids(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
        )

    @classmethod
    def get_interaction_frequencies(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
    ) -> tuple[tuple[tuple[str, int], ...], int]:
        return CandleClosureDB.get_interaction_frequencies(
            symbol=symbol,
            timeframe=timeframe,
        )

    @classmethod
    def get_interaction_group_frequencies(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
    ) -> tuple[tuple[tuple[str, int], ...], int]:
        return CandleClosureDB.get_interaction_group_frequencies(
            symbol=symbol,
            timeframe=timeframe,
        )

    @classmethod
    def delete(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            time: datetime,
    ) -> None:
        CandleClosureDB.delete(symbol, timeframe, time)

    @staticmethod
    def _measurements(
            previous: Candle,
            current: Candle,
    ) -> tuple[float, float | None, float | None, float | None,
                      float | None, float | None, float | None]:
        """Private strategy implementation omitted.  measurements performs proprietary market-event analysis."""
        pass

    @classmethod
    def scan(
            cls,
            candles: Sequence[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            *,
            rebuild: bool = False,
    ) -> list[CandleClosure]:
        """Private strategy implementation omitted. scan performs proprietary market-event analysis."""
        pass

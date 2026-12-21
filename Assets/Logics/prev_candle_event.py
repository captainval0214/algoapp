from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from Assets.Data.Helpers.prev_candle_event import PrevCandleEventDB
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Models.prev_candle_event import Pivot, PrevCandleEvent


@dataclass(frozen=True, slots=True)
class PrevCandleEventScanner:
    """Scan a closed timeframe candle for M1 sweeps of the prior candle."""

    symbol: Symbol

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, Symbol) or self.symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")

    @staticmethod
    def _validate_time(value: datetime, name: str) -> None:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} must be a datetime.")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware.")

    def scan(self,timeframe:TimeFrame) -> tuple[PrevCandleEvent, ...]:
        """Private strategy implementation omitted. scan performs proprietary market-event analysis."""
        pass

    def run(self, *, timeframe: TimeFrame) -> tuple[PrevCandleEvent, ...]:
        """Private strategy implementation omitted. run performs proprietary market-event analysis."""
        pass

    @classmethod
    def get_event_at(
            cls,
            *,
            symbol: Symbol,
            timeframe: TimeFrame,
            candle: Candle,
            tf_cap: TimeFrame | None = None,
            include_current_timeframe: bool = False,
    ) -> tuple[PrevCandleEvent, ...]:
        """Return sweep events during the candle, from selected source timeframes."""
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(candle, Candle):
            raise TypeError("candle must be a Candle.")
        if tf_cap is not None and not isinstance(tf_cap, TimeFrame):
            raise TypeError("tf_cap must be a TimeFrame or None.")
        if not isinstance(include_current_timeframe, bool):
            raise TypeError("include_current_timeframe must be a bool.")

        m1_start, m1_end = timeframe.get_m1_time_range(candle.time)

        source_timeframes = (
                ((timeframe,) if include_current_timeframe else ())
                + timeframe.get_above()
        )

        if tf_cap is not None:
            try:
                cap_index = source_timeframes.index(tf_cap)
            except ValueError as exc:
                requirement = (
                    "the candle timeframe or higher"
                    if include_current_timeframe
                    else "higher than the candle timeframe"
                )
                raise ValueError(f"tf_cap must be {requirement}.") from exc

            source_timeframes = source_timeframes[: cap_index + 1]

        if not source_timeframes:
            return ()

        event_range = PrevCandleEventDB.get_for_window(
            symbol=symbol,
            start_time=m1_start,
            end_time=m1_end,
            timeframes=source_timeframes,
        )

        return tuple(
            replace(
                event,
                is_respected=cls.was_respected(
                    pivot=event.pivot,
                    level=event.level,
                    candle=candle,
                ),
            )
            for event in event_range
        )


    @staticmethod
    def was_respected(
            *,
            pivot: Pivot,
            level: float,
            candle: Candle,
    ) -> bool:
        """Private strategy implementation omitted. was respected performs proprietary market-event analysis."""
        pass

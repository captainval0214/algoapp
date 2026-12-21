from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Utils.general import get_pip_size


@dataclass(frozen=True, slots=True)
class CISD:
    id: int | None = None
    rallies: tuple[Candle, ...] = ()
    direction: Direction = Direction.NONE
    confirmation_time: datetime | None = None
    symbol: Symbol | None = None
    timeframe: TimeFrame | None = None

    def __post_init__(self) -> None:
        rallies = tuple(self.rallies)

        if any(not isinstance(candle, Candle) for candle in rallies):
            raise TypeError("rallies must contain only Candle objects.")

        object.__setattr__(
            self,
            "rallies",
            tuple(sorted(rallies, key=lambda candle: candle.time)),
        )
        if self.direction.is_none:
            raise ValueError("CISD direction must not be none.")

    from datetime import timedelta

    @property
    def duration(self) -> timedelta:
        """Elapsed time from the first rally candle to the CISD confirmation."""
        if not self.rallies:
            raise ValueError("CISD has no rallies.")
        return self.time_strict - min(rally.time for rally in self.rallies)

    @property
    def time(self) -> datetime | None:
        if self.confirmation_time is not None:
            return self.confirmation_time
        if self.rallies:
            return self.rallies[-1].time
        return None

    def _rallies_and_peak(self) -> tuple[tuple[Candle, ...], Candle]:
        rallies = tuple(
            sorted(
                (
                    candle
                    for candle in self.rallies
                    if candle.time <= self.time_strict
                ),
                key=lambda candle: candle.time,
            )
        )
        if not rallies:
            raise ValueError(f"CISD {self.id} has no rallies through confirmation.")

        if self.direction is Direction.BULLISH:
            peak = min(rallies, key=lambda candle: candle.low)
        elif self.direction is Direction.BEARISH:
            peak = max(rallies, key=lambda candle: candle.high)
        else:
            raise ValueError("CISD direction must be bullish or bearish.")

        return rallies, peak

    @property
    def rallies_from_peak(self) -> tuple[Candle, ...]:
        """Return rallies from the directional extreme through confirmation."""
        rallies, peak = self._rallies_and_peak()
        return tuple(candle for candle in rallies if candle.time >= peak.time)

    @property
    def rallies_to_peak(self) -> tuple[Candle, ...]:
        """Return rallies from the beginning through the directional extreme."""
        rallies, peak = self._rallies_and_peak()
        return tuple(candle for candle in rallies if candle.time <= peak.time)

    @property
    def fvg_time_window(self) -> tuple[datetime, ...]:
        """Return rally candle times plus the time one candle after the last."""
        if self.timeframe is None:
            raise ValueError("CISD has no timeframe.")

        times = tuple(sorted(rally.time for rally in self.rallies_from_peak))
        if not times:
            return ()

        return *times, self.timeframe.get_next_candle_time(times[-1])

    @property
    def fvg_time(self) -> tuple[tuple[datetime, datetime], ...]:
        """Return each three-candle FVG window as (first_time, third_time)."""
        times = self.fvg_time_window
        return tuple(zip(times, times[2:]))

    @property
    def time_strict(self) -> datetime:
        if self.time is None:
            raise ValueError("CISD has no timestamp.")
        return self.time

    @property
    def timeframe_strict(self) -> TimeFrame:
        if self.timeframe is None:
            raise ValueError("CISD has no Timeframe.")
        return self.timeframe

    @property
    def start_time(self) -> datetime | None:
        return min(r.time for r in self.rallies) if self.rallies else None

    def get_rallies(self) -> list[Candle]:
        """Return rallies in chronological order as a separate list."""
        return list(self.rallies)

    def get_early_rallies(self) -> list[Candle]:
        """Return rallies strictly before the confirmation candle."""
        confirmation_time = self.time
        if confirmation_time is None:
            return []

        return [
            candle
            for candle in self.rallies
            if candle.time < confirmation_time
        ]

    def _require_early_rallies(self) -> tuple[Candle, ...]:
        if self.direction not in (Direction.BULLISH, Direction.BEARISH):
            raise ValueError("CISD direction must be bullish or bearish.")

        early_rallies = tuple(self.get_early_rallies())
        if not early_rallies:
            raise ValueError(
                "CISD needs at least one rally before confirmation."
            )
        return early_rallies

    @property
    def open_price(self) -> float:
        early_rallies = self._require_early_rallies()
        opens = [float(candle.open) for candle in early_rallies]

        if self.direction is Direction.BULLISH:
            return max(opens)
        return min(opens)

    @property
    def lowest_body(self) -> float:
        early_rallies = self._require_early_rallies()
        return min(
            min(float(candle.open), float(candle.close))
            for candle in early_rallies
        )

    @property
    def highest_body(self) -> float:
        early_rallies = self._require_early_rallies()
        return max(
            max(float(candle.open), float(candle.close))
            for candle in early_rallies

        )

    @property
    def stop_size(self) -> float:
        """Return the CISD stop distance."""
        candle = self.as_candle()

        if self.direction is Direction.BULLISH:
            return abs(candle.close - candle.low)

        if self.direction is Direction.BEARISH:
            return abs(candle.high - candle.close)

        raise ValueError("CISD direction must be bullish or bearish.")

    @property
    def stop_size_pips(self) -> float:
        """Return the CISD stop distance. in Pips"""
        return self.stop_size / get_pip_size(self.symbol)

    def as_candle(self) -> Candle:
        """Build a synthetic OHLC candle from pre-confirmation rallies.

        The wick bounds cover the pre-confirmation rally range. The open and
        close retain the CISD's directional body-boundary formulas. This is
        an aggregate representation, not an actual market candle.
        """
        early_rallies = self._require_early_rallies()

        rally_opens = [float(candle.open) for candle in early_rallies]
        rally_body_lows = [
            min(float(candle.open), float(candle.close))
            for candle in early_rallies
        ]
        rally_body_highs = [
            max(float(candle.open), float(candle.close))
            for candle in early_rallies
        ]

        high_price = max(float(candle.high) for candle in early_rallies)
        low_price = min(float(candle.low) for candle in early_rallies)
        ral = self.rallies
        if self.direction is Direction.BULLISH:
            candle_open = min(rally_body_lows)
            candle_close = max(rally_opens)
            low_price = min(c.low for c in ral)
        elif self.direction is Direction.BEARISH:
            candle_open = max(rally_body_highs)
            candle_close = min(rally_opens)
            high_price = max(c.high for c in ral)
        else:
            raise ValueError("CISD direction must be bullish or bearish.")

        return Candle(
            open=candle_open,
            high=high_price,
            low=low_price,
            close=candle_close,
            time=self.time_strict,
        )

    @property
    def is_valid(self) -> bool:
        if self.direction not in (Direction.BULLISH, Direction.BEARISH):
            return False
        if not self.rallies:
            return False

        confirmation_time = self.time
        if confirmation_time is None:
            return False

        if self.confirmation_time is not None and not any(
                candle.time == confirmation_time for candle in self.rallies
        ):
            return False

        return any(
            candle.time < confirmation_time for candle in self.rallies
        )

    @property
    def lowest(self) -> float:
        if not self.rallies:
            raise ValueError("CISD has no rallies.")
        return min(float(candle.low) for candle in self.rallies)

    @property
    def highest(self) -> float:
        if not self.rallies:
            raise ValueError("CISD has no rallies.")
        return max(float(candle.high) for candle in self.rallies)

    @property
    def price_range(self) -> tuple[float, float]:
        return self.lowest, self.highest

    @staticmethod
    def is_direction(candle: Candle, direction: Direction) -> bool:
        if direction is Direction.BULLISH:
            return candle.is_bullish
        if direction is Direction.BEARISH:
            return candle.is_bearish
        return False

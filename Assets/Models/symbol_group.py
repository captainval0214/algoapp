from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Utils.general import check_order


@dataclass(frozen=True, slots=True)
class CandlePair:
    timeframe: TimeFrame
    symbols: tuple[Symbol, Symbol]
    candles: tuple[Candle, Candle]

    def __post_init__(self) -> None:
        if not isinstance(self.timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

        if not isinstance(self.symbols, tuple) or len(self.symbols) != 2:
            raise TypeError("symbols must be a tuple containing two Symbols.")

        left_symbol, right_symbol = self.symbols

        if not isinstance(left_symbol, Symbol):
            raise TypeError("The first symbol must be a Symbol.")
        if not isinstance(right_symbol, Symbol):
            raise TypeError("The second symbol must be a Symbol.")
        if left_symbol == right_symbol:
            raise ValueError("The paired symbols must be distinct.")

        check_order(self.symbols)

        if not isinstance(self.candles, tuple) or len(self.candles) != 2:
            raise TypeError("candles must be a tuple containing two Candles.")

        left_candle, right_candle = self.candles

        if not isinstance(left_candle, Candle):
            raise TypeError("The first item must be a Candle.")
        if not isinstance(right_candle, Candle):
            raise TypeError("The second item must be a Candle.")
        if left_candle.time != right_candle.time:
            raise ValueError("Paired candles must have the same timestamp.")

    @property
    def time(self) -> datetime:
        """Return the shared timestamp of the paired candles."""
        return self.candles[0].time

    @staticmethod
    def _validate_candles(
        candles: Sequence[Candle],
        name: str,
    ) -> None:
        if not isinstance(candles, Sequence):
            raise TypeError(f"{name} must be a sequence of Candle objects.")
        if not candles:
            raise ValueError(f"{name} cannot be empty.")
        if any(not isinstance(candle, Candle) for candle in candles):
            raise TypeError(f"{name} must contain only Candle objects.")

        timezone_awareness = {
            candle.time.utcoffset() is not None
            for candle in candles
        }
        if len(timezone_awareness) != 1:
            raise ValueError(
                f"{name} cannot mix timezone-aware and naive timestamps."
            )

        for previous, current in zip(candles, candles[1:]):
            try:
                is_increasing = current.time > previous.time
            except TypeError as exc:
                raise ValueError(
                    f"{name} timestamps must be comparable."
                ) from exc

            if not is_increasing:
                raise ValueError(
                    f"{name} must be in strictly increasing time order "
                    "with no duplicate timestamps."
                )

    @classmethod
    def merge_candles(
        cls,
        timeframe: TimeFrame,
        candles: tuple[Sequence[Candle], Sequence[Candle]],
        symbols: tuple[Symbol, Symbol],
    ) -> tuple[CandlePair, ...]:
        """Pair candles at shared timestamps.

        In both tuples, item 0 is the left symbol and item 1 is the right.
        """
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

        if not isinstance(candles, tuple) or len(candles) != 2:
            raise TypeError(
                "candles must be a tuple containing two candle sequences."
            )
        if not isinstance(symbols, tuple) or len(symbols) != 2:
            raise TypeError("symbols must be a tuple containing two Symbols.")

        left_candles, right_candles = candles
        left_symbol, right_symbol = symbols

        if not isinstance(left_symbol, Symbol):
            raise TypeError("The first symbol must be a Symbol.")
        if not isinstance(right_symbol, Symbol):
            raise TypeError("The second symbol must be a Symbol.")
        if left_symbol == right_symbol:
            raise ValueError("The paired symbols must be distinct.")

        check_order(symbols)

        cls._validate_candles(left_candles, "left_candles")
        cls._validate_candles(right_candles, "right_candles")

        left_is_aware = left_candles[0].time.utcoffset() is not None
        right_is_aware = right_candles[0].time.utcoffset() is not None
        if left_is_aware != right_is_aware:
            raise ValueError(
                "Both candle sequences must use aware timestamps "
                "or both use naive timestamps."
            )

        pairs: list[CandlePair] = []
        left_index = 0
        right_index = 0

        while (
            left_index < len(left_candles)
            and right_index < len(right_candles)
        ):
            left_candle = left_candles[left_index]
            right_candle = right_candles[right_index]

            try:
                same_time = left_candle.time == right_candle.time
                left_is_earlier = left_candle.time < right_candle.time
            except TypeError as exc:
                raise ValueError(
                    "Candle timestamps from both symbols must be comparable."
                ) from exc

            if same_time:
                pairs.append(
                    cls(
                        timeframe=timeframe,
                        symbols=symbols,
                        candles=(left_candle, right_candle),
                    )
                )
                left_index += 1
                right_index += 1
            elif left_is_earlier:
                left_index += 1
            else:
                right_index += 1

        if not pairs:
            raise ValueError("The symbols have no shared candle timestamps.")

        return tuple(pairs)
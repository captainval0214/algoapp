from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame


@dataclass(frozen=True, slots=True)
class CandleRelationshipRecord:
    left_symbol: Symbol
    right_symbol: Symbol
    timeframe: TimeFrame
    time: datetime
    left_trend: Direction
    right_trend: Direction

    high_smt_symbol: Symbol | None = None
    high_smt_close_through: bool | None = None
    low_smt_symbol: Symbol | None = None
    low_smt_close_through: bool | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.left_symbol, Symbol):
            raise TypeError("left_symbol must be a Symbol.")
        if not isinstance(self.right_symbol, Symbol):
            raise TypeError("right_symbol must be a Symbol.")
        if self.left_symbol is self.right_symbol:
            raise ValueError("The paired symbols must be distinct.")
        if not isinstance(self.timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(self.time, datetime):
            raise TypeError("time must be a datetime.")
        if not isinstance(self.left_trend, Direction):
            raise TypeError("left_trend must be a Direction.")
        if not isinstance(self.right_trend, Direction):
            raise TypeError("right_trend must be a Direction.")

        self._validate_smt_side(
            "high",
            self.high_smt_symbol,
            self.high_smt_close_through,
        )
        self._validate_smt_side(
            "low",
            self.low_smt_symbol,
            self.low_smt_close_through,
        )

    def _validate_smt_side(
        self,
        name: str,
        symbol: Symbol | None,
        close_through: bool | None,
    ) -> None:
        if symbol is not None:
            if not isinstance(symbol, Symbol):
                raise TypeError(f"{name}_smt_symbol must be a Symbol or None.")
            if symbol not in (self.left_symbol, self.right_symbol):
                raise ValueError(f"{name}_smt_symbol must be in the pair.")

        if close_through is not None and not isinstance(close_through, bool):
            raise TypeError(f"{name}_smt_close_through must be a bool or None.")

        if (symbol is None) != (close_through is None):
            raise ValueError(
                f"{name} SMT symbol and close-through value must both be "
                "present or both be None."
            )

    @property
    def high_smt(self) -> bool:
        return self.high_smt_symbol is not None

    @property
    def low_smt(self) -> bool:
        return self.low_smt_symbol is not None

    @property
    def has_smt(self) -> bool:
        return self.high_smt or self.low_smt

    @property
    def has_psp(self) -> bool:
        return (
            self.left_trend is not Direction.NONE
            and self.right_trend is not Direction.NONE
            and self.left_trend is not self.right_trend
        )
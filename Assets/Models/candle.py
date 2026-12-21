from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast

import pandas as pd
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Utils.general import get_point_size
import json
from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class Quote:
    bid: float
    ask: float


@dataclass(frozen=True, slots=True)
class CandleQuotes:
    open: Quote
    high: Quote
    low: Quote
    close: Quote


@dataclass(frozen=True, slots=True)
class Candle:
    """Represents one OHLC candle, optionally with its spread in points."""

    time: datetime
    open: float
    high: float
    low: float
    close: float
    _spread: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.time, datetime):
            raise TypeError("time must be a datetime.")

        if self.high <= self.low:
            raise ValueError("high must be greater than low.")
        if not self.low <= self.open <= self.high:
            raise ValueError("open must be between low and high.")
        if not self.low <= self.close <= self.high:
            raise ValueError("close must be between low and high.")

        if self._spread is not None:
            if isinstance(self._spread, bool) or not isinstance(self._spread, int):
                raise TypeError("_spread must be an integer or None.")
            if self._spread < 0:
                raise ValueError("_spread cannot be negative.")

    def to_obj(self) -> dict[str, object]:
        """Return a JSON-compatible representation of this candle."""
        return {
            "time": self.time.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "spread": self._spread,
        }

    def to_str(self) -> str:
        """Return this candle as a compact JSON string."""
        return json.dumps(self.to_obj(), separators=(",", ":"))

    @classmethod
    def from_obj(cls, value: Mapping[str, object]) -> Candle:
        """Build a candle from a mapping produced by to_obj()."""
        if not isinstance(value, Mapping):
            raise TypeError("value must be a mapping.")

        raw_time = value.get("time")
        if isinstance(raw_time, datetime):
            candle_time = raw_time
        elif isinstance(raw_time, str):
            try:
                candle_time = datetime.fromisoformat(raw_time)
            except ValueError as exc:
                raise ValueError("time must be a valid ISO datetime.") from exc
        else:
            raise TypeError("time must be a datetime or ISO datetime string.")

        def read_price(name: str) -> float:
            price = value.get(name)
            if isinstance(price, bool) or not isinstance(price, (int, float)):
                raise TypeError(f"{name} must be a number.")
            return float(price)

        spread = value.get("spread", value.get("_spread"))
        if spread is not None and (
                isinstance(spread, bool) or not isinstance(spread, int)
        ):
            raise TypeError("spread must be an integer or None.")

        return cls(
            time=candle_time,
            open=read_price("open"),
            high=read_price("high"),
            low=read_price("low"),
            close=read_price("close"),
            _spread=spread,
        )

    @classmethod
    def from_str(cls, value: str) -> Candle:
        """Build a candle from a JSON string produced by to_str()."""
        if not isinstance(value, str):
            raise TypeError("value must be a string.")

        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("value must contain valid JSON.") from exc

        if not isinstance(parsed, dict):
            raise ValueError("JSON value must be an object.")

        return cls.from_obj(parsed)

    def get_spread(self, symbol: Symbol) -> float:
        """Return this candle's spread as a price distance."""
        if not isinstance(symbol, Symbol):
            raise TypeError("symbol must be a Symbol.")
        if self._spread is None:
            raise ValueError(
                "This candle has no recorded spread; load it from MT5 data."
            )

        # Treat an MT5 zero spread as the configured 0.6-point fallback.
        spread_points = 0.6 if self._spread == 0 else self._spread
        return spread_points * get_point_size(symbol)

    def get_quote(self, symbol: Symbol) -> CandleQuotes:
        """Build approximate bid/ask OHLC quotes from bid OHLC and candle spread."""
        spread = self.get_spread(symbol)

        return CandleQuotes(
            open=Quote(bid=self.open, ask=self.open + spread),
            high=Quote(bid=self.high, ask=self.high + spread),
            low=Quote(bid=self.low, ask=self.low + spread),
            close=Quote(bid=self.close, ask=self.close + spread),
        )

    @classmethod
    def from_dataframes(cls, df: pd.DataFrame) -> list[Candle]:
        """Create candles from a DataFrame, skipping zero-range rows."""
        return [
            cls.from_tuple(row)
            for row in df.itertuples()
            if row.high != row.low
        ]

    @classmethod
    def from_tuple(cls, row: Any) -> Candle:
        """Create a candle from a row returned by DataFrame.itertuples()."""
        spread = getattr(row, "spread", None)
        if pd.isna(spread):
            spread: int | None = None
        else:
            spread = int(cast(int | float, spread))

        return cls(
            time=row.Index,
            open=float(row.open),
            high=float(row.high),
            low=float(row.low),
            close=float(row.close),
            _spread=spread,
        )


    @property
    def range(self) -> float:
        """Return the total candle range."""
        return self.high - self.low

    @property
    def body(self) -> float:
        """Return the absolute candle body size."""
        return abs(self.close - self.open)

    @property
    def up(self) -> float:
        """Return the upper wick size."""
        return self.high - max(self.open, self.close)

    @property
    def down(self) -> float:
        """Return the lower wick size."""
        return min(self.open, self.close) - self.low

    @property
    def up_ratio(self) -> float:
        """Return the upper wick as a proportion of the candle range."""
        return self.up / self.range if self.range else 0.0

    @property
    def body_ratio(self) -> float:
        """Return the body as a proportion of the candle range."""
        return self.body / self.range if self.range else 0.0

    @property
    def down_ratio(self) -> float:
        """Return the lower wick as a proportion of the candle range."""
        return self.down / self.range if self.range else 0.0

    @property
    def direction(self) -> Direction:
        if self.close > self.open:
            return Direction.BULLISH
        if self.close < self.open:
            return Direction.BEARISH
        return Direction.NONE

    @property
    def is_doji(self) -> bool:
        return self.open == self.close

    @property
    def is_bullish(self) -> bool:
        return self.direction.is_bullish

    @property
    def is_bearish(self) -> bool:
        return self.direction.is_bearish

from __future__ import annotations

from enum import StrEnum



class Direction(StrEnum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    NONE = "NONE"

    @classmethod
    def from_int(cls, value: int) -> Direction:
        """Convert 1 or -1 to a direction; return NONE for other integers."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("value must be an integer.")
        if value == 1:
            return cls.BULLISH
        if value == -1:
            return cls.BEARISH
        return cls.NONE

    @classmethod
    def from_prefix(cls, prefix: str) -> Direction:
        """Convert a candle shape class-ID prefix to a direction."""
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string.")

        try:
            return {
                "B": cls.BULLISH,
                "S": cls.BEARISH,
                "D": cls.NONE,
            }[prefix]
        except KeyError as error:
            raise ValueError("prefix must be 'B', 'S', or 'D'.") from error

    @property
    def prefix(self) -> str:
        return {
            Direction.BULLISH: "B",
            Direction.BEARISH: "S",
            Direction.NONE: "D",
        }[self]

    @property
    def is_bullish(self) -> bool:
        return self is Direction.BULLISH

    @property
    def is_bearish(self) -> bool:
        return self is Direction.BEARISH

    @property
    def is_none(self) -> bool:
        return self is Direction.NONE




class PriceInteraction(StrEnum):
    BL = "BL"
    EQ = "EQ"
    AB = "AB"

    def __str__(self) -> str:
        return {
            PriceInteraction.BL: "Below",
            PriceInteraction.EQ: "Equal",
            PriceInteraction.AB: "Above",
        }[self]


class Pivot(StrEnum):
    HIGH = "HIGH"
    LOW = "LOW"

    @property
    def is_high(self) -> bool:
        return self is Pivot.HIGH

    @property
    def is_low(self) -> bool:
        return self is Pivot.LOW



class TradeStatus(StrEnum):
    """Status labels for a CISD trade or order."""

    PENDING = "pending"
    OPEN = "open"
    WIN = "win"
    LOSS = "loss"
    BE = "be"
    TIMEOUT = "timeout"
    UNFILLED = "unfilled"

    @staticmethod
    def resolved_types() -> tuple[TradeStatus]:
        return _resold

    @property
    def is_resolved(self) -> bool:
        return self in _resold

    @property
    def is_closed(self) -> bool:
        return self not in (
            TradeStatus.PENDING,
            TradeStatus.OPEN,
        )

    @property
    def is_active(self) -> bool:
        return not self.is_closed

    @property
    def is_filled(self) -> bool:
        return self not in (TradeStatus.PENDING, TradeStatus.UNFILLED)

    @property
    def is_open(self) -> bool:
        return self == TradeStatus.OPEN

    @property
    def is_win(self) -> bool:
        return self == TradeStatus.WIN

    @property
    def is_loss(self) -> bool:
        return self == TradeStatus.LOSS

    @property
    def is_be(self) -> bool:
        return self == TradeStatus.BE

    @property
    def is_timeout(self) -> bool:
        return self == TradeStatus.TIMEOUT

    @property
    def is_unfilled(self) -> bool:
        return self == TradeStatus.UNFILLED


_resold = (
    TradeStatus.WIN,
    TradeStatus.LOSS,
    TradeStatus.BE,
)

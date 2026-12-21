from collections.abc import Iterable

from Assets.Models.candle import Candle


def sort_candles(
    candles: Iterable[Candle],
    *,
    reverse: bool = False,
) -> list[Candle]:
    """Return candles sorted by time, oldest first by default."""
    return sorted(
        candles,
        key=lambda candle: candle.time,
        reverse=reverse,
    )
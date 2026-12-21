from __future__ import annotations

import datetime
from math import isfinite
from typing import NamedTuple

from Assets.Enums.symbol import AssetClass, Symbol


class _SymbolSize(NamedTuple):
    pip: float
    point: float


# FX sizes are derived from quote currency. Non-FX sizes are explicit.
_SPECIAL_SIZES: dict[Symbol, _SymbolSize] = {
    Symbol.BTCUSD: _SymbolSize(pip=0.1, point=0.1),
    Symbol.ETHUSD: _SymbolSize(pip=0.1, point=0.1),
    Symbol.XAUUSD: _SymbolSize(pip=0.1, point=0.1),
    Symbol.XAGUSD: _SymbolSize(pip=0.01, point=0.01),
    Symbol.XPTUSD: _SymbolSize(pip=0.1, point=0.1),
    Symbol.XPDUSD: _SymbolSize(pip=0.1, point=0.1)

    # Add broker-confirmed values for:
    # Symbol.XAUUSD, Symbol.XAGUSD, Symbol.XPTUSD, Symbol.XPDUSD
}
avg_spread_pips: dict[Symbol, _SymbolSize]
avg_spread_pips = {Symbol.EURUSD: 0.9, Symbol.GBPUSD: 1.1, Symbol.GBPNZD: 2.0, Symbol.AUDNZD: 1.3, Symbol.GBPCAD: 1.5,
                   Symbol.USDCHF: 0.8, Symbol.AUDJPY: 1.1, Symbol.USDJPY: 0.8, Symbol.NZDUSD: 1.1, Symbol.GBPJPY: 1.6,
                   Symbol.USDCAD: 1.0, Symbol.EURNZD: 1.7, Symbol.EURAUD: 1.2, Symbol.AUDCHF: 1.1, Symbol.NZDCHF: 1.2,
                   Symbol.CADJPY: 1.2, Symbol.AUDUSD: 0.8, Symbol.GBPCHF: 1.3, Symbol.EURJPY: 1.2, Symbol.NZDJPY: 1.2,
                   Symbol.EURCAD: 1.4, Symbol.EURCHF: 1.4, Symbol.NZDCAD: 1.3, Symbol.CHFJPY: 1.1, Symbol.CADCHF: 1.1,
                   Symbol.AUDCAD: 1.2, Symbol.GBPAUD: 1.5, Symbol.EURGBP: 1.3}

# Backward-compatible name.
pip_spreads = avg_spread_pips


def get_average_spread(symbol: Symbol) -> float:
    if not isinstance(symbol, Symbol):
        raise TypeError("symbol must be a Symbol.")
    if symbol is Symbol.NONE:
        raise ValueError("Symbol.NONE has no average spread.")

    try:
        spread = avg_spread_pips[symbol]
        return spread
    except KeyError as exc:
        raise ValueError(
            f"No average spread configured for {symbol.value}."
        ) from exc


def _fx_size(symbol: Symbol) -> _SymbolSize:
    """Return conventional FX pip and point sizes from the quote currency."""
    if not symbol.is_fx:
        raise ValueError(f"{symbol.value} is not an FX pair.")

    pip = 0.01 if symbol.quote == "JPY" else 0.0001
    return _SymbolSize(pip=pip, point=pip / 10)


def _build_symbol_sizes() -> dict[Symbol, _SymbolSize]:
    sizes: dict[Symbol, _SymbolSize] = {}

    for symbol in Symbol:
        if symbol is Symbol.NONE:
            continue

        if symbol.asset_class in {
            AssetClass.FX_MAJOR,
            AssetClass.FX_MINOR,
        }:
            sizes[symbol] = _fx_size(symbol)
        elif symbol in _SPECIAL_SIZES:
            sizes[symbol] = _SPECIAL_SIZES[symbol]

    return sizes


_SYMBOL_SIZES = _build_symbol_sizes()

PIP_SIZE: dict[Symbol, float] = {
    symbol: size.pip
    for symbol, size in _SYMBOL_SIZES.items()
}
POINT_SIZE: dict[Symbol, float] = {
    symbol: size.point
    for symbol, size in _SYMBOL_SIZES.items()
}


def get_unconfigured_size_symbols() -> tuple[Symbol, ...]:
    """Return tradable symbols missing explicit or derived sizes."""
    return tuple(
        symbol
        for symbol in Symbol
        if symbol is not Symbol.NONE and symbol not in _SYMBOL_SIZES
    )


def validate_size_coverage() -> None:
    """Raise if any tradable Symbol lacks pip or point sizing."""
    missing = get_unconfigured_size_symbols()
    if missing:
        names = ", ".join(symbol.value for symbol in missing)
        raise RuntimeError(f"Configure pip and point sizes for: {names}")


def get_size(symbol: Symbol, *, pips: bool = True) -> float:
    if not isinstance(symbol, Symbol):
        raise TypeError("symbol must be a Symbol.")
    if symbol is Symbol.NONE:
        raise ValueError("Symbol.NONE has no pip or point size.")
    if not isinstance(pips, bool):
        raise TypeError("pips must be a bool.")

    sizes = PIP_SIZE if pips else POINT_SIZE
    try:
        return sizes[symbol]
    except KeyError as exc:
        unit = "pip" if pips else "point"
        raise ValueError(
            f"No {unit} size configured for {symbol.value}."
        ) from exc


def get_pip_size(symbol: Symbol) -> float:
    return get_size(symbol, pips=True)


def get_point_size(symbol: Symbol) -> float:
    return get_size(symbol, pips=False)


def check_order(symbols: tuple[Symbol, Symbol]) -> None:
    """Validate that two distinct tradable symbols are alphabetically ordered."""
    if not isinstance(symbols, tuple) or len(symbols) != 2:
        raise TypeError("symbols must be a tuple containing two Symbols.")

    left_symbol, right_symbol = symbols
    if any(
            not isinstance(symbol, Symbol) or symbol is Symbol.NONE
            for symbol in symbols
    ):
        raise TypeError("Both values must be tradable Symbols.")
    if left_symbol is right_symbol:
        raise ValueError("A PSP requires two different symbols.")
    if left_symbol.value > right_symbol.value:
        raise ValueError("PSP symbols must be in alphabetical order.")


def get_pct_distance(p1: float, p2: float) -> float:
    for name, value in (("p1", p1), ("p2", p2)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number.")
        if not isfinite(value):
            raise ValueError(f"{name} must be finite.")

    midpoint = abs((p1 + p2) / 2)
    if midpoint == 0:
        return 0.0 if p1 == p2 else float("inf")

    return abs(p2 - p1) / midpoint * 100


def get_quarter(n: int, length: int) -> int:
    if length <= 0 or not 0 <= n < length:
        raise ValueError("Invalid position or length")

    return (n * 4 // length) + 1

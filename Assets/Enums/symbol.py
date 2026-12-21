from __future__ import annotations

from enum import StrEnum


class AssetClass(StrEnum):
    FX_MAJOR = "FX_MAJOR"
    FX_MINOR = "FX_MINOR"
    PRECIOUS_METAL = "PRECIOUS_METAL"
    COMMODITY = "COMMODITY"
    CRYPTO = "CRYPTO"
    NONE = "NONE"

class Symbol(StrEnum):
    # Major FX pairs
    NONE = "NONE"
    EURUSD = "EURUSD"
    GBPUSD = "GBPUSD"
    USDJPY = "USDJPY"
    USDCHF = "USDCHF"
    USDCAD = "USDCAD"
    AUDUSD = "AUDUSD"
    NZDUSD = "NZDUSD"

    # Minor FX pairs / crosses
    EURGBP = "EURGBP"
    EURJPY = "EURJPY"
    EURCHF = "EURCHF"
    EURAUD = "EURAUD"
    EURCAD = "EURCAD"
    EURNZD = "EURNZD"

    GBPJPY = "GBPJPY"
    GBPCHF = "GBPCHF"
    GBPAUD = "GBPAUD"
    GBPCAD = "GBPCAD"
    GBPNZD = "GBPNZD"

    AUDJPY = "AUDJPY"
    AUDCHF = "AUDCHF"
    AUDCAD = "AUDCAD"
    AUDNZD = "AUDNZD"

    NZDJPY = "NZDJPY"
    NZDCHF = "NZDCHF"
    NZDCAD = "NZDCAD"

    CADJPY = "CADJPY"
    CADCHF = "CADCHF"
    CHFJPY = "CHFJPY"

    # Crypto
    BTCUSD = "BTCUSD"
    ETHUSD = "ETHUSD"

    # Precious metals
    XAUUSD = "XAUUSD"  # Gold
    XAGUSD = "XAGUSD"  # Silver
    XPTUSD = "XPTUSD"  # Platinum
    XPDUSD = "XPDUSD"  # Palladium

    # --- Parsing / Lookup ---
    @classmethod
    def parse(cls, value: str | None) -> Symbol | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError("value must be a string or None.")

        normalized = value.strip().upper()
        if not normalized or normalized == cls.NONE.value:
            return None

        try:
            return cls(normalized)
        except ValueError:
            return None

    @property
    def base(self) -> str:
        if self is Symbol.NONE:
            raise ValueError("Symbol.NONE has no base currency.")
        return self.value[:3]

    @property
    def quote(self) -> str:
        if self is Symbol.NONE:
            raise ValueError("Symbol.NONE has no quote currency.")
        return self.value[3:]

    @property
    def asset_class(self) -> AssetClass:
        if self is Symbol.NONE:
            return AssetClass.NONE
        if self in _MAJORS:
            return AssetClass.FX_MAJOR
        if self in _MINORS:
            return AssetClass.FX_MINOR
        if self in _PRECIOUS_METALS:
            return AssetClass.PRECIOUS_METAL
        if self in _CRYPTOS:
            return AssetClass.CRYPTO
        if self in _COMMODITIES:
            return AssetClass.COMMODITY
        raise ValueError(f"{self.value} has no asset classification.")

    @classmethod
    def all(cls) -> tuple[Symbol, ...]:
        """Return all tradable symbols, excluding NONE."""
        return tuple(symbol for symbol in cls if symbol is not cls.NONE)

    @property
    def is_major(self) -> bool:
        return self in _MAJORS

    @property
    def is_minor(self) -> bool:
        return self in _MINORS

    @property
    def is_fx(self) -> bool:
        return self in _FX

    @property
    def is_precious_metal(self) -> bool:
        return self in _PRECIOUS_METALS

    @property
    def is_commodity(self) -> bool:
        return self in _COMMODITIES

    @property
    def is_crypto(self) -> bool:
        return self in _CRYPTOS


    @classmethod
    def majors(cls) -> frozenset[Symbol]:
        return _MAJORS

    @classmethod
    def minors(cls) -> frozenset[Symbol]:
        return _MINORS

    @classmethod
    def fx(cls) -> frozenset[Symbol]:
        return _FX

    @classmethod
    def precious_metals(cls) -> frozenset[Symbol]:
        return _PRECIOUS_METALS

    @classmethod
    def commodities(cls) -> frozenset[Symbol]:
        return _COMMODITIES

    @classmethod
    def cryptos(cls) -> frozenset[Symbol]:
        return _CRYPTOS


_MAJORS: frozenset[Symbol] = frozenset({
    Symbol.EURUSD,
    Symbol.GBPUSD,
    Symbol.USDJPY,
    Symbol.USDCHF,
    Symbol.USDCAD,
    Symbol.AUDUSD,
    Symbol.NZDUSD,
})

_MINORS: frozenset[Symbol] = frozenset({
    Symbol.EURGBP,
    Symbol.EURJPY,
    Symbol.EURCHF,
    Symbol.EURAUD,
    Symbol.EURCAD,
    Symbol.EURNZD,
    Symbol.GBPJPY,
    Symbol.GBPCHF,
    Symbol.GBPAUD,
    Symbol.GBPCAD,
    Symbol.GBPNZD,
    Symbol.AUDJPY,
    Symbol.AUDCHF,
    Symbol.AUDCAD,
    Symbol.AUDNZD,
    Symbol.NZDJPY,
    Symbol.NZDCHF,
    Symbol.NZDCAD,
    Symbol.CADJPY,
    Symbol.CADCHF,
    Symbol.CHFJPY,
})

_FX: frozenset[Symbol] = _MAJORS | _MINORS

_CRYPTOS: frozenset[Symbol] = frozenset({
    Symbol.BTCUSD,
    Symbol.ETHUSD,
})

_PRECIOUS_METALS: frozenset[Symbol] = frozenset({
    Symbol.XAUUSD,
    Symbol.XAGUSD,
    Symbol.XPTUSD,
    Symbol.XPDUSD,
})

# Ready to expand later with energy/agriculture (e.g., _PRECIOUS_METALS | _ENERGY)
_COMMODITIES: frozenset[Symbol] = _PRECIOUS_METALS


_CLASS_GROUPS = (_MAJORS, _MINORS, _CRYPTOS, _COMMODITIES)
_CLASSIFIED_SYMBOLS = set().union(*_CLASS_GROUPS)
_TRADABLE_SYMBOLS = set(Symbol) - {Symbol.NONE}

if sum(map(len, _CLASS_GROUPS)) != len(_CLASSIFIED_SYMBOLS):
    raise RuntimeError("A Symbol appears in more than one asset group.")

_unclassified = _TRADABLE_SYMBOLS - _CLASSIFIED_SYMBOLS
_unknown = _CLASSIFIED_SYMBOLS - _TRADABLE_SYMBOLS

if _unclassified or _unknown:
    details = []
    if _unclassified:
        details.append(
            "unclassified: "
            + ", ".join(sorted(symbol.value for symbol in _unclassified))
        )
    if _unknown:
        details.append(
            "not declared in Symbol: "
            + ", ".join(sorted(symbol.value for symbol in _unknown))
        )
    raise RuntimeError("; ".join(details))
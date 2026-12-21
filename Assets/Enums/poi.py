# Assets/Enums/poi.py
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from enum import StrEnum

from Assets.Config.sessions import (
    KILLZONE_WINDOWS,
    NEW_YORK,
    TradingSession,
)


class POIType(StrEnum):
    OB = "OB"
    FVG = "FVG"
    SUPPLY='SUPPLY'
    DEMAND='DEMAND'

    SWING = "SWING"
    SWING_HIGH = "SWING_HIGH"
    SWING_LOW = "SWING_LOW"




    ASIA_KZ_HIGH = "ASIA_KZ_HIGH"
    ASIA_KZ_LOW = "ASIA_KZ_LOW"
    LONDON_KZ_HIGH = "LONDON_KZ_HIGH"
    LONDON_KZ_LOW = "LONDON_KZ_LOW"
    NY_AM_KZ_HIGH = "NY_AM_KZ_HIGH"
    NY_AM_KZ_LOW = "NY_AM_KZ_LOW"
    LDN_CLOSE_KZ_HIGH = "LDN_CLOSE_KZ_HIGH"
    LDN_CLOSE_KZ_LOW = "LDN_CLOSE_KZ_LOW"





    @property
    def is_bsl(self) -> bool:
        return self in _BSL_TYPES

    @property
    def is_ssl(self) -> bool:
        return self in _SSL_TYPES

    @property
    def is_ob(self) -> bool:
        return self is POIType.OB

    @property
    def is_fvg(self) -> bool:
        return self is POIType.FVG

    @property
    def is_supply(self) -> bool:
        return self is POIType.SUPPLY

    @property
    def is_demand(self) -> bool:
        return self is POIType.DEMAND



    @property
    def is_swing(self) -> bool:
        return self is POIType.SWING

    @property
    def is_swing_high(self) -> bool:
        return self is POIType.SWING_HIGH

    @property
    def is_swing_low(self) -> bool:
        return self is POIType.SWING_LOW



    @property
    def is_killzone(self) -> bool:
        return self in _KILLZONE_SESSIONS


    @staticmethod
    def snr()->Sequence[POIType]:
        return POIType.SUPPLY,POIType.DEMAND


    def get_killzone_time_range(
        self,
        calendar_date: date,
    ) -> tuple[datetime, datetime]:
        """Return this kill zone's New York-local start and exclusive end."""
        if isinstance(calendar_date, datetime) or not isinstance(calendar_date, date):
            raise TypeError("calendar_date must be a date, not a datetime.")

        session = _KILLZONE_SESSIONS.get(self)
        if session is None:
            raise ValueError(f"{self.value} is not a killzone POI type.")

        start_clock, end_clock = KILLZONE_WINDOWS[session]
        end_date = calendar_date + timedelta(days=end_clock <= start_clock)

        start = datetime.combine(
            calendar_date,
            start_clock,
            tzinfo=NEW_YORK,
        )
        end = datetime.combine(
            end_date,
            end_clock,
            tzinfo=NEW_YORK,
        )
        return start, end

    @classmethod
    def get_killzone_types(cls) -> tuple[POIType, ...]:
        """Return all killzone high and low POI types."""
        return tuple(
            poi_type
            for poi_type in cls
            if poi_type in _KILLZONE_SESSIONS
        )


_BSL_TYPES = {
    POIType.SWING_HIGH,
    POIType.ASIA_KZ_HIGH,
    POIType.LONDON_KZ_HIGH,
    POIType.NY_AM_KZ_HIGH,
    POIType.LDN_CLOSE_KZ_HIGH,

}

_SSL_TYPES = {
    POIType.SWING_LOW,
    POIType.ASIA_KZ_LOW,
    POIType.LONDON_KZ_LOW,
    POIType.NY_AM_KZ_LOW,
    POIType.LDN_CLOSE_KZ_LOW,

}

_KILLZONE_SESSIONS: dict[POIType, TradingSession] = {
    POIType.ASIA_KZ_HIGH: TradingSession.ASIA,
    POIType.ASIA_KZ_LOW: TradingSession.ASIA,
    POIType.LONDON_KZ_HIGH: TradingSession.LONDON,
    POIType.LONDON_KZ_LOW: TradingSession.LONDON,
    POIType.NY_AM_KZ_HIGH: TradingSession.NY_AM,
    POIType.NY_AM_KZ_LOW: TradingSession.NY_AM,
    POIType.LDN_CLOSE_KZ_HIGH: TradingSession.LDN_CLOSE,
    POIType.LDN_CLOSE_KZ_LOW: TradingSession.LDN_CLOSE,
}
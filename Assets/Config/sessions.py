# Assets/Config/sessions.py
from __future__ import annotations

from datetime import datetime, time
from enum import StrEnum
from zoneinfo import ZoneInfo


NEW_YORK = ZoneInfo("America/New_York")


class TradingSession(StrEnum):
    ASIA = "ASIA"
    LONDON = "LONDON"
    NY_AM = "NY_AM"
    LDN_CLOSE = "LDN_CLOSE"
    NY_LAUNCH = "NY_LAUNCH"
    NY_PM = "NY_PM"


# End times are exclusive. Asia runs from 20:00 until midnight.
KILLZONE_WINDOWS: dict[TradingSession, tuple[time, time]] = {
    TradingSession.ASIA: (time(20), time(0)),
    TradingSession.LONDON: (time(2), time(5)),
    TradingSession.NY_AM: (time(7), time(10)),
    TradingSession.LDN_CLOSE: (time(10), time(12)),
    TradingSession.NY_LAUNCH: (time(12), time(13)),
    TradingSession.NY_PM: (time(13), time(15)),
}


def get_session_phase(value: datetime) -> str:
    """Return the active killzone or the next kill zone's PRE label."""
    if not isinstance(value, datetime):
        raise TypeError("value must be a datetime.")

    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=NEW_YORK)
    else:
        value = value.astimezone(NEW_YORK)

    current = value.timetz().replace(tzinfo=None)

    for session, (start, end) in KILLZONE_WINDOWS.items():
        if start < end:
            is_active = start <= current < end
        else:
            is_active = current >= start or current < end

        if is_active:
            return f"IN_{session.value}"

    current_minute = current.hour * 60 + current.minute

    def minutes_until(_start: time) -> int:
        start_minute = _start.hour * 60 + _start.minute
        return (start_minute - current_minute) % (24 * 60)

    next_session = min(
        KILLZONE_WINDOWS,
        key=lambda sess: minutes_until(KILLZONE_WINDOWS[sess][0]),
    )
    return f"PRE_{next_session.value}"
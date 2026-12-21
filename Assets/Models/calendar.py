from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from Assets.Enums.calendar import CalendarCategory, CalendarEvent


class CalendarImpact(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    NONE = "None"

    @property
    def is_high(self) -> bool:
        return self is CalendarImpact.HIGH

    @property
    def is_medium(self) -> bool:
        return self is CalendarImpact.MEDIUM

    @property
    def is_low(self) -> bool:
        return self is CalendarImpact.LOW

    @property
    def is_none(self) -> bool:
        return self is CalendarImpact.NONE


class Currency(StrEnum):
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    JPY = "JPY"
    CHF = "CHF"
    CAD = "CAD"
    AUD = "AUD"
    NZD = "NZD"


@dataclass(frozen=True, slots=True)
class Calendar:
    datetime_utc: datetime
    datetime_ny: datetime
    currency: Currency
    impact: CalendarImpact
    event: str

    @property
    def time(self) -> datetime:
        """Convenience alias for the app's New York calendar time."""
        return self.datetime_ny

    @property
    def event_type(self) -> CalendarEvent:
        """Common event enum, or OTHER for an uncommon label."""
        return CalendarEvent.from_label(self.event)

    @property
    def event_category(self) -> CalendarCategory:
        """Broad category inferred from the original event label."""
        return CalendarCategory.from_label(self.event)

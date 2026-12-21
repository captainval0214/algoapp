from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from Assets.Data.Helpers.calendar import CalendarDB as Db
from Assets.Enums.calendar import CalendarEvent
from Assets.Models.calendar import Calendar, CalendarImpact, Currency


_CALENDAR_COLUMNS = (
    "datetime_utc",
    "datetime_ny",
    "currency",
    "impact",
    "event",
)
_DEFAULT_CSV_PATH = Path("Assets/Data/forex_factory_clean.csv")


class Calendars:
    """Load, persist, query, and present economic calendar events."""

    @staticmethod
    def from_csv_row(row: Mapping[str, str]) -> Calendar:
        missing = set(_CALENDAR_COLUMNS) - row.keys()
        if missing:
            raise ValueError(f"Missing calendar columns: {sorted(missing)}")

        return Calendar(
            datetime_utc=datetime.fromisoformat(row["datetime_utc"].strip()),
            datetime_ny=datetime.fromisoformat(row["datetime_ny"].strip()),
            currency=Currency(row["currency"].strip().upper()),
            impact=CalendarImpact(row["impact"].strip().title()),
            event=row["event"].strip(),
        )

    @classmethod
    def load_csv(
        cls,
        csv_path: str | Path = _DEFAULT_CSV_PATH,
    ) -> list[Calendar]:
        frame = pd.read_csv(
            csv_path,
            dtype=str,
            keep_default_na=False,
        )

        missing = set(_CALENDAR_COLUMNS) - set(frame.columns)
        if missing:
            raise ValueError(f"Missing calendar columns: {sorted(missing)}")

        records = frame.loc[:, list(_CALENDAR_COLUMNS)].to_dict(orient="records")
        return [cls.from_csv_row(record) for record in records]

    @classmethod
    def import_csv(cls, csv_path: str | Path = _DEFAULT_CSV_PATH) -> int:
        """Load CSV events and insert them into the database."""
        return Db.save_many(cls.load_csv(csv_path))

    @staticmethod
    def save(events: Sequence[Calendar]) -> int:
        """Insert events and return the number of newly saved rows."""
        return Db.save_many(events)

    @staticmethod
    def get_all(*, limit: int | None = None) -> list[Calendar]:
        return Db.get_all(limit=limit)

    @staticmethod
    def get_between(
        start_ny: datetime,
        end_ny: datetime,
        *,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> list[Calendar]:
        return Db.get_between(
            start_ny,
            end_ny,
            currency=currency,
            impact=impact,
        )

    @staticmethod
    def get_for_day(
        day: date,
        *,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> list[Calendar]:
        return Db.get_for_day(day, currency=currency, impact=impact)

    @staticmethod
    def get_by_currency(
        currency: Currency,
        *,
        start_ny: datetime | None = None,
        end_ny: datetime | None = None,
    ) -> list[Calendar]:
        return Db.get_by_currency(
            currency,
            start_ny=start_ny,
            end_ny=end_ny,
        )

    @staticmethod
    def get_by_impact(
        impact: CalendarImpact,
        *,
        start_ny: datetime | None = None,
        end_ny: datetime | None = None,
    ) -> list[Calendar]:
        return Db.get_by_impact(
            impact,
            start_ny=start_ny,
            end_ny=end_ny,
        )

    @staticmethod
    def get_upcoming(
        from_ny: datetime,
        *,
        limit: int = 50,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> list[Calendar]:
        return Db.get_upcoming(
            from_ny,
            limit=limit,
            currency=currency,
            impact=impact,
        )

    @staticmethod
    def get_next(
        after_ny: datetime,
        *,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> Calendar | None:
        return Db.get_next(
            after_ny,
            currency=currency,
            impact=impact,
        )

    @classmethod
    def get_by_event_name(
            cls,
            event_name: str,
            *,
            start_ny: datetime | None = None,
            end_ny: datetime | None = None,
            currency: Currency | None = None,
            impact: CalendarImpact | None = None,
            limit: int | None = None,
    ) -> list[Calendar]:
        """Return events matching their original CSV event label."""
        return Db.get_by_event_name(
            start_ny=start_ny,
            end_ny=end_ny,
            currency=currency,
            impact=impact,
            event_name=event_name,
            limit=limit,
        )

    @classmethod
    def get_by_tier(
            cls,
            tier: int,
            *,
            start_ny: datetime | None = None,
            end_ny: datetime | None = None,
            currency: Currency | None = None,
            impact: CalendarImpact | None = None,
            limit: int | None = None,
    ) -> list[Calendar]:
        events = CalendarEvent.tier(tier)
        print(events)

        return Db.get_by_tier(
            tier_events=events,
            start_ny=start_ny,
            end_ny=end_ny,
            currency=currency,
            impact=impact,
            limit=limit,
        )

    @staticmethod
    def to_dataframe(events: Sequence[Calendar]) -> pd.DataFrame:
        """Return events with datetime_ny as the DataFrame index."""
        frame = pd.DataFrame(
            [
                {
                    "datetime_utc": event.datetime_utc,
                    "datetime_ny": event.datetime_ny,
                    "currency": event.currency.value,
                    "impact": event.impact.value,
                    "event": event.event,
                }
                for event in events
            ],
            columns=_CALENDAR_COLUMNS,
        )
        return frame.set_index("datetime_ny")

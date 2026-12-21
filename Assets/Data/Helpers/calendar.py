from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Iterator, Sequence

from Assets.Config.db_path import CALENDAR_DB_PATH
from Assets.Enums.calendar import CalendarEvent
from Assets.Models.calendar import Calendar, CalendarImpact, Currency


_DB_PATH: Path = CALENDAR_DB_PATH
_TABLE = "economy_calendar"


class CalendarDB:
    """SQLite storage and queries for economic calendar events."""

    @staticmethod
    @contextmanager
    def _connection() -> Iterator[sqlite3.Connection]:
        _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(_DB_PATH, timeout=30)
        connection.row_factory = sqlite3.Row

        try:
            connection.execute("PRAGMA journal_mode = WAL")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @classmethod
    def create_table(cls) -> None:
        with cls._connection() as connection:
            connection.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {_TABLE} (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    datetime_utc TEXT NOT NULL,
                    datetime_ny  TEXT NOT NULL,
                    currency     TEXT NOT NULL,
                    impact       TEXT NOT NULL,
                    event        TEXT NOT NULL,
                    UNIQUE (
                        datetime_utc,
                        datetime_ny,
                        currency,
                        impact,
                        event
                    )
                )
                """
            )
            connection.execute(
                f"""
                CREATE INDEX IF NOT EXISTS idx_{_TABLE}_datetime_ny
                ON {_TABLE} (datetime_ny)
                """
            )
            connection.execute(
                f"""
                CREATE INDEX IF NOT EXISTS idx_{_TABLE}_currency_impact
                ON {_TABLE} (currency, impact)
                """
            )

    @staticmethod
    def _validate_calendar(event: Calendar) -> None:
        if not isinstance(event, Calendar):
            raise TypeError("Expected a Calendar object.")
        if not isinstance(event.currency, Currency):
            raise TypeError("event.currency must be a Currency.")
        if not isinstance(event.impact, CalendarImpact):
            raise TypeError("event.impact must be a CalendarImpact.")
        if not isinstance(event.datetime_utc, datetime):
            raise TypeError("event.datetime_utc must be a datetime.")
        if not isinstance(event.datetime_ny, datetime):
            raise TypeError("event.datetime_ny must be a datetime.")

    @staticmethod
    def _validate_filters(
        currency: Currency | None,
        impact: CalendarImpact | None,
    ) -> None:
        if currency is not None and not isinstance(currency, Currency):
            raise TypeError("currency must be a Currency.")
        if impact is not None and not isinstance(impact, CalendarImpact):
            raise TypeError("impact must be a CalendarImpact.")

    @staticmethod
    def _values(event: Calendar) -> tuple[str, str, str, str, str]:
        return (
            event.datetime_utc.isoformat(),
            event.datetime_ny.isoformat(),
            event.currency.value,
            event.impact.value,
            event.event,
        )

    @classmethod
    def save_many(cls, events: Sequence[Calendar]) -> int:
        """Insert events idempotently and return the number inserted."""
        if not events:
            return 0

        for event in events:
            cls._validate_calendar(event)

        cls.create_table()
        values = [cls._values(event) for event in events]

        with cls._connection() as connection:
            cursor = connection.executemany(
                f"""
                INSERT OR IGNORE INTO {_TABLE} (
                    datetime_utc,
                    datetime_ny,
                    currency,
                    impact,
                    event
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                values,
            )
            return cursor.rowcount

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Calendar:
        return Calendar(
            datetime_utc=datetime.fromisoformat(row["datetime_utc"]),
            datetime_ny=datetime.fromisoformat(row["datetime_ny"]),
            currency=Currency(row["currency"]),
            impact=CalendarImpact(row["impact"]),
            event=row["event"],
        )

    @classmethod
    def _get_events(
            cls,
            *,
            start_ny: datetime | None = None,
            end_ny: datetime | None = None,
            start_exclusive: bool = False,
            end_exclusive: bool = False,
            currency: Currency | None = None,
            impact: CalendarImpact | None = None,
            event_name: str | None = None,
            event_types: Sequence[CalendarEvent] | None = None,
            limit: int | None = None,
    ) -> list[Calendar]:
        if start_ny is not None and not isinstance(start_ny, datetime):
            raise TypeError("start_ny must be a datetime.")
        if end_ny is not None and not isinstance(end_ny, datetime):
            raise TypeError("end_ny must be a datetime.")
        if start_ny is not None and end_ny is not None and start_ny > end_ny:
            raise ValueError("start_ny cannot be after end_ny.")
        if limit is not None and (
                isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0
        ):
            raise ValueError("limit must be a positive integer.")
        if event_name is not None:
            if not isinstance(event_name, str) or not event_name.strip():
                raise ValueError("event_name must be a non-empty string.")
            event_name = event_name.strip()

        cls._validate_filters(currency, impact)

        if event_types is not None:
            event_types = tuple(event_types)
            if any(not isinstance(item, CalendarEvent) for item in event_types):
                raise TypeError("event_types must contain CalendarEvent values.")
            if not event_types:
                return []

        cls.create_table()

        conditions: list[str] = []
        parameters: list[str | int] = []

        if start_ny is not None:
            operator = ">" if start_exclusive else ">="
            conditions.append(f"datetime_ny {operator} ?")
            parameters.append(start_ny.isoformat())

        if end_ny is not None:
            operator = "<" if end_exclusive else "<="
            conditions.append(f"datetime_ny {operator} ?")
            parameters.append(end_ny.isoformat())

        if currency is not None:
            conditions.append("currency = ?")
            parameters.append(currency.value)

        if impact is not None:
            conditions.append("impact = ?")
            parameters.append(impact.value)

        if event_name is not None:
            conditions.append("event = ? COLLATE NOCASE")
            parameters.append(event_name)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        # Event-type classification is performed by CalendarEvent.from_label(),
        # so apply the limit after filtering by type.
        apply_limit_in_sql = limit is not None and event_types is None
        limit_clause = "LIMIT ?" if apply_limit_in_sql else ""
        if apply_limit_in_sql:
            parameters.append(limit)

        with cls._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT datetime_utc, datetime_ny, currency, impact, event
                FROM {_TABLE}
                {where_clause}
                ORDER BY datetime_ny ASC, id ASC
                {limit_clause}
                """,
                parameters,
            ).fetchall()

        events = [cls._from_row(row) for row in rows]

        if event_types is not None:
            allowed_types = set(event_types)
            events = [item for item in events if item.event_type in allowed_types]

        if limit is not None and event_types is not None:
            events = events[:limit]

        return events

    @classmethod
    def get_all(cls, *, limit: int | None = None) -> list[Calendar]:
        """Return all events in chronological order."""
        return cls._get_events(limit=limit)

    @classmethod
    def get_between(
        cls,
        start_ny: datetime,
        end_ny: datetime,
        *,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> list[Calendar]:
        """Return events in an inclusive New York time range."""
        return cls._get_events(
            start_ny=start_ny,
            end_ny=end_ny,
            currency=currency,
            impact=impact,
        )

    @classmethod
    def get_for_day(
        cls,
        day: date,
        *,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> list[Calendar]:
        """Return events for one New York calendar date."""
        if isinstance(day, datetime) or not isinstance(day, date):
            raise TypeError("day must be a date.")

        start_ny = datetime.combine(day, time.min)
        end_ny = datetime.combine(day + timedelta(days=1), time.min)

        return cls._get_events(
            start_ny=start_ny,
            end_ny=end_ny,
            end_exclusive=True,
            currency=currency,
            impact=impact,
        )

    @classmethod
    def get_by_currency(
        cls,
        currency: Currency,
        *,
        start_ny: datetime | None = None,
        end_ny: datetime | None = None,
    ) -> list[Calendar]:
        """Return events for one currency, optionally within a time range."""
        return cls._get_events(
            start_ny=start_ny,
            end_ny=end_ny,
            currency=currency,
        )

    @classmethod
    def get_by_impact(
        cls,
        impact: CalendarImpact,
        *,
        start_ny: datetime | None = None,
        end_ny: datetime | None = None,
    ) -> list[Calendar]:
        """Return events with one impact level, optionally within a time range."""
        return cls._get_events(
            start_ny=start_ny,
            end_ny=end_ny,
            impact=impact,
        )

    @classmethod
    def get_upcoming(
        cls,
        from_ny: datetime,
        *,
        limit: int = 50,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> list[Calendar]:
        """Return events at or after a time, in chronological order."""
        return cls._get_events(
            start_ny=from_ny,
            currency=currency,
            impact=impact,
            limit=limit,
        )

    @classmethod
    def get_next(
        cls,
        after_ny: datetime,
        *,
        currency: Currency | None = None,
        impact: CalendarImpact | None = None,
    ) -> Calendar | None:
        """Return the first event strictly after a time, if one exists."""
        events = cls._get_events(
            start_ny=after_ny,
            start_exclusive=True,
            currency=currency,
            impact=impact,
            limit=1,
        )
        return events[0] if events else None

    @classmethod
    def get_by_event_type(
            cls,
            event_type: CalendarEvent,
            *,
            start_ny: datetime | None = None,
            end_ny: datetime | None = None,
            currency: Currency | None = None,
            impact: CalendarImpact | None = None,
            limit: int | None = None,
    ) -> list[Calendar]:
        """Return events that map to a canonical CalendarEvent enum."""
        if not isinstance(event_type, CalendarEvent):
            raise TypeError("event_type must be a CalendarEvent.")

        return cls._get_events(
            start_ny=start_ny,
            end_ny=end_ny,
            currency=currency,
            impact=impact,
            event_types=(event_type,),
            limit=limit,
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
        return cls._get_events(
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
            tier_events: tuple[CalendarEvent],
            *,
            start_ny: datetime | None = None,
            end_ny: datetime | None = None,
            currency: Currency | None = None,
            impact: CalendarImpact | None = None,
            limit: int | None = None,
    ) -> list[Calendar]:
        """Return events assigned to tier 1, 2, or 3."""



        return cls._get_events(
            start_ny=start_ny,
            end_ny=end_ny,
            currency=currency,
            impact=impact,
            event_types=tier_events,
            limit=limit,
        )
from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock
from typing import ClassVar, Iterator

from Assets.Config.db_path import PREV_CANDLE_EV_DB_PATH
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.prev_candle_event import Pivot, PrevCandleEvent


class PrevCandleEventDB:
    """Persist M1 interactions with previous timeframe candle levels."""

    _TABLE = "prev_candle_events"
    _SELECT_COLUMNS = """
        symbol, timeframe, time, pivot, level, candle_time
    """

    _initialized: ClassVar[bool] = False
    _init_lock: ClassVar[Lock] = Lock()

    @classmethod
    @contextmanager
    def _connection(cls) -> Iterator[sqlite3.Connection]:
        PREV_CANDLE_EV_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(PREV_CANDLE_EV_DB_PATH, timeout=30)
        connection.row_factory = sqlite3.Row

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _validate_symbol(symbol: Symbol) -> None:
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")

    @staticmethod
    def _validate_time(value: datetime, name: str) -> None:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} must be a datetime.")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware.")

    @classmethod
    def _utc_key(cls, value: datetime, name: str) -> str:
        """Build an indexable chronological key without changing stored time."""
        cls._validate_time(value, name)
        return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

    @staticmethod
    def _validate_optional_filters(
        timeframe: TimeFrame | None,
        pivot: Pivot | None,
    ) -> None:
        if timeframe is not None and not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame or None.")
        if pivot is not None and not isinstance(pivot, Pivot):
            raise TypeError("pivot must be a Pivot or None.")

    @staticmethod
    def _normalize_timeframes(
        timeframes: Sequence[TimeFrame] | None,
    ) -> tuple[TimeFrame, ...] | None:
        if timeframes is None:
            return None
        if isinstance(timeframes, (str, bytes)) or not isinstance(
            timeframes, Sequence
        ):
            raise TypeError("timeframes must be a sequence of TimeFrame values.")
        if any(not isinstance(item, TimeFrame) for item in timeframes):
            raise TypeError("timeframes must contain only TimeFrame values.")
        return tuple(dict.fromkeys(timeframes))

    @classmethod
    def _create_events_table(
        cls,
        connection: sqlite3.Connection,
    ) -> None:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {cls._TABLE} (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol          TEXT NOT NULL,
                timeframe       TEXT NOT NULL,
                time            TEXT NOT NULL,
                time_utc        TEXT NOT NULL,
                pivot           TEXT NOT NULL,
                level           REAL NOT NULL,
                candle_time     TEXT NOT NULL,
                candle_time_utc TEXT NOT NULL,
                UNIQUE (symbol, timeframe, time, pivot)
            )
            """
        )

    @classmethod
    def _create_table(cls) -> None:
        if cls._initialized:
            return

        with cls._init_lock:
            if cls._initialized:
                return

            with cls._connection() as connection:
                cls._create_events_table(connection)

                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_prev_candle_events_window
                    ON prev_candle_events (symbol, candle_time_utc)
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_prev_candle_events_source
                    ON prev_candle_events (symbol, timeframe, time_utc)
                    """
                )

            cls._initialized = True

    @staticmethod
    def _from_row(row: sqlite3.Row) -> PrevCandleEvent:
        return PrevCandleEvent(
            symbol=Symbol(row["symbol"]),
            timeframe=TimeFrame(row["timeframe"]),
            time=datetime.fromisoformat(row["time"]),
            pivot=Pivot(row["pivot"]),
            level=float(row["level"]),
            candle_time=datetime.fromisoformat(row["candle_time"]),
        )

    @classmethod
    def _fetch(
        cls,
        clauses: list[str],
        params: list[object],
        *,
        newest_first: bool = False,
        limit: int | None = None,
    ) -> tuple[PrevCandleEvent, ...]:
        cls._create_table()

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order = "DESC" if newest_first else "ASC"
        limit_sql = "LIMIT ?" if limit is not None else ""
        if limit is not None:
            params.append(limit)

        with cls._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {cls._SELECT_COLUMNS}
                FROM {cls._TABLE}
                {where_sql}
                ORDER BY candle_time_utc {order}, id {order}
                {limit_sql}
                """,
                params,
            ).fetchall()

        return tuple(cls._from_row(row) for row in rows)

    @classmethod
    def save_many(cls, events: Sequence[PrevCandleEvent]) -> int:
        """Save events once per source candle and pivot; return inserted count."""
        if isinstance(events, (str, bytes)) or not isinstance(events, Sequence):
            raise TypeError("events must be a sequence of PrevCandleEvent objects.")
        if any(not isinstance(event, PrevCandleEvent) for event in events):
            raise TypeError("events must contain only PrevCandleEvent objects.")
        if not events:
            return 0

        cls._create_table()

        values = [
            (
                event.symbol.value,
                event.timeframe.value,
                event.time.isoformat(),  # Keep the original New York timestamp.
                cls._utc_key(event.time, "time"),
                event.pivot.value,
                float(event.level),
                event.candle_time.isoformat(),
                cls._utc_key(event.candle_time, "candle_time"),
            )
            for event in events
        ]

        with cls._connection() as connection:
            before = connection.total_changes
            connection.executemany(
                """
                INSERT INTO prev_candle_events (
                    symbol, timeframe, time, time_utc,
                    pivot, level, candle_time, candle_time_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (symbol, timeframe, time, pivot) DO NOTHING
                """,
                values,
            )
            return connection.total_changes - before

    @classmethod
    def get_by_symbol(
        cls,
        *,
        symbol: Symbol,
        timeframe: TimeFrame | None = None,
        pivot: Pivot | None = None,
    ) -> tuple[PrevCandleEvent, ...]:
        """Return a symbol's events in chronological interaction order."""
        cls._validate_symbol(symbol)
        cls._validate_optional_filters(timeframe, pivot)

        clauses = ["symbol = ?"]
        params: list[object] = [symbol.value]

        if timeframe is not None:
            clauses.append("timeframe = ?")
            params.append(timeframe.value)
        if pivot is not None:
            clauses.append("pivot = ?")
            params.append(pivot.value)

        return cls._fetch(clauses, params)

    @classmethod
    def get_for_window(
        cls,
        *,
        symbol: Symbol,
        start_time: datetime,
        end_time: datetime,
        timeframes: Sequence[TimeFrame] | None = None,
    ) -> tuple[PrevCandleEvent, ...]:
        """Return events whose M1 interaction time is within the inclusive window."""
        cls._validate_symbol(symbol)
        cls._validate_time(start_time, "start_time")
        cls._validate_time(end_time, "end_time")

        _start_key = cls._utc_key(start_time, "start_time")
        _end_key = cls._utc_key(end_time, "end_time")
        if _start_key > _end_key:
            raise ValueError("start_time must not be after end_time.")

        _timeframes = cls._normalize_timeframes(timeframes)
        if _timeframes == ():
            return ()

        clauses = [
            "symbol = ?",
            "candle_time_utc >= ?",
            "candle_time_utc <= ?",
        ]
        params: list[object] = [symbol.value, _start_key, _end_key]

        if _timeframes is not None:
            placeholders = ", ".join("?" for _ in _timeframes)
            clauses.append(f"timeframe IN ({placeholders})")
            params.extend(item.value for item in _timeframes)

        return cls._fetch(clauses, params)

    @classmethod
    def get_last_event(
        cls,
        *,
        symbol: Symbol,
        timeframe: TimeFrame | None = None,
        pivot: Pivot | None = None,
    ) -> PrevCandleEvent | None:
        """Return the latest M1 mitigation/interaction event for a symbol."""
        cls._validate_symbol(symbol)
        cls._validate_optional_filters(timeframe, pivot)

        clauses = ["symbol = ?"]
        params: list[object] = [symbol.value]

        if timeframe is not None:
            clauses.append("timeframe = ?")
            params.append(timeframe.value)
        if pivot is not None:
            clauses.append("pivot = ?")
            params.append(pivot.value)

        events = cls._fetch(
            clauses,
            params,
            newest_first=True,
            limit=1,
        )
        return events[0] if events else None

    @classmethod
    def get_existing_level_keys(
        cls,
        *,
        symbol: Symbol,
        timeframes: Sequence[TimeFrame],
        source_start: datetime,
    ) -> set[tuple[TimeFrame, datetime, Pivot]]:
        """Return already-interacted source candle/pivot keys from a start time."""
        cls._validate_symbol(symbol)
        cls._validate_time(source_start, "source_start")

        _timeframes = cls._normalize_timeframes(timeframes)
        if not _timeframes:
            return set()

        placeholders = ", ".join("?" for _ in _timeframes)
        cls._create_table()

        with cls._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT timeframe, time, pivot
                FROM {cls._TABLE}
                WHERE symbol = ?
                  AND timeframe IN ({placeholders})
                  AND time_utc >= ?
                """,
                (
                    symbol.value,
                    *(item.value for item in _timeframes),
                    cls._utc_key(source_start, "source_start"),
                ),
            ).fetchall()

        return {
            (
                TimeFrame(row["timeframe"]),
                datetime.fromisoformat(row["time"]),
                Pivot(row["pivot"]),
            )
            for row in rows
        }
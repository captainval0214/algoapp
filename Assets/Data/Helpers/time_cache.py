from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator

from Assets.Config.db_path import CANDLE_CACHE_DB_PATH
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame


CursorRecord = tuple[Symbol, TimeFrame, datetime]


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(CANDLE_CACHE_DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _create_table() -> None:
    with _connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS timeframe_cursors (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                last_time TEXT NOT NULL,
                PRIMARY KEY (symbol, timeframe)
            )
            """
        )


def _validate_market(symbol: Symbol, timeframe: TimeFrame) -> None:
    if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
        raise TypeError("symbol must be a tradable Symbol.")
    if not isinstance(timeframe, TimeFrame):
        raise TypeError("timeframe must be a TimeFrame.")


def _validate_time(last_time: datetime) -> None:
    if not isinstance(last_time, datetime):
        raise TypeError("last_time must be a datetime.")
    if last_time.tzinfo is None or last_time.utcoffset() is None:
        raise ValueError("last_time must be timezone-aware.")


def _record_from_row(row: sqlite3.Row) -> CursorRecord:
    return (
        Symbol(row["symbol"]),
        TimeFrame(row["timeframe"]),
        datetime.fromisoformat(row["last_time"]),
    )


class TimeFrameCursorDB:
    """Store one cursor per symbol and timeframe."""

    @staticmethod
    def init_db() -> None:
        _create_table()

    @staticmethod
    def save(
        symbol: Symbol,
        timeframe: TimeFrame,
        last_time: datetime,
    ) -> None:
        _validate_market(symbol, timeframe)
        _validate_time(last_time)
        _create_table()

        with _connection() as connection:
            connection.execute(
                """
                INSERT INTO timeframe_cursors (symbol, timeframe, last_time)
                VALUES (?, ?, ?)
                ON CONFLICT (symbol, timeframe) DO UPDATE SET
                    last_time = excluded.last_time
                """,
                (
                    symbol.value,
                    timeframe.value,
                    last_time.isoformat(),
                ),
            )

    @staticmethod
    def get(
        symbol: Symbol,
        timeframe: TimeFrame,
    ) -> datetime | None:
        _validate_market(symbol, timeframe)
        _create_table()

        with _connection() as connection:
            row = connection.execute(
                """
                SELECT last_time
                FROM timeframe_cursors
                WHERE symbol = ? AND timeframe = ?
                """,
                (symbol.value, timeframe.value),
            ).fetchone()

        return (
            datetime.fromisoformat(row["last_time"])
            if row is not None
            else None
        )

    @staticmethod
    def get_all(
        symbol: Symbol | None = None,
        timeframe: TimeFrame | None = None,
    ) -> list[CursorRecord]:
        if symbol is not None and (
            not isinstance(symbol, Symbol) or symbol is Symbol.NONE
        ):
            raise TypeError("symbol must be a tradable Symbol or None.")
        if timeframe is not None and not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame or None.")

        conditions: list[str] = []
        params: list[str] = []

        if symbol is not None:
            conditions.append("symbol = ?")
            params.append(symbol.value)
        if timeframe is not None:
            conditions.append("timeframe = ?")
            params.append(timeframe.value)

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        _create_table()

        with _connection() as connection:
            rows = connection.execute(
                f"""
                SELECT symbol, timeframe, last_time
                FROM timeframe_cursors
                {where_sql}
                ORDER BY symbol, timeframe
                """,
                params,
            ).fetchall()

        return [_record_from_row(row) for row in rows]

    @staticmethod
    def delete(symbol: Symbol, timeframe: TimeFrame) -> None:
        _validate_market(symbol, timeframe)
        _create_table()

        with _connection() as connection:
            connection.execute(
                """
                DELETE FROM timeframe_cursors
                WHERE symbol = ? AND timeframe = ?
                """,
                (symbol.value, timeframe.value),
            )
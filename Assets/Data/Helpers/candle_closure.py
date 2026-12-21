from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import TYPE_CHECKING, Iterator

from Assets.Config.db_path import CANDLE_CLOSURE_DB_PATH
from Assets.Enums.general import Direction, PriceInteraction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle_closure import  get_group_by_id

if TYPE_CHECKING:
    from Assets.Logics.candle_closure import CandleClosure


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(CANDLE_CLOSURE_DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _canonical_interaction_id(interaction_id: str) -> str:
    if not isinstance(interaction_id, str):
        raise TypeError("interaction_id must be a string.")

    parts = interaction_id.split("-")

    if len(parts) == 7:
        try:
            Direction(parts[6])
        except ValueError as exc:
            raise ValueError(
                f"Invalid legacy interaction ID: {interaction_id!r}."
            ) from exc
        parts = parts[:6]

    if len(parts) != 6:
        raise ValueError(
            f"Interaction ID must have six price relations: {interaction_id!r}."
        )

    try:
        return "-".join(PriceInteraction(part).value for part in parts)
    except ValueError as exc:
        raise ValueError(f"Invalid interaction ID: {interaction_id!r}.") from exc


def _create_tables() -> None:
    with _connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS candle_closures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                time TEXT NOT NULL,
                geometry_id TEXT NOT NULL,
                interaction_id TEXT NOT NULL,
                group_name TEXT NOT NULL DEFAULT 'others',
                previous_range REAL,
                high_vs_previous_high REAL,
                low_vs_previous_low REAL,
                close_vs_previous_high REAL,
                close_vs_previous_low REAL,
                open_vs_previous_high REAL,
                open_vs_previous_low REAL,
                UNIQUE (symbol, timeframe, time)
            )
            """
        )

        # Add the new measurement columns to an existing closure table without
        # deleting its saved records.
        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(candle_closures)"
            ).fetchall()
        }
        migrations = {
            "group_name": "TEXT NOT NULL DEFAULT 'others'",
            "previous_range": "REAL",
            "high_vs_previous_high": "REAL",
            "low_vs_previous_low": "REAL",
            "close_vs_previous_high": "REAL",
            "close_vs_previous_low": "REAL",
            "open_vs_previous_high": "REAL",
            "open_vs_previous_low": "REAL",
        }
        for column_name, column_type in migrations.items():
            if column_name not in existing_columns:
                connection.execute(
                    f"ALTER TABLE candle_closures "
                    f"ADD COLUMN {column_name} {column_type}"
                )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
                idx_candle_closures_symbol_timeframe_time
            ON candle_closures (symbol, timeframe, time)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
                idx_candle_closures_interaction_id
            ON candle_closures (interaction_id)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
                idx_candle_closures_group_name
            ON candle_closures (group_name)
            """
        )


def _validate_market(
    symbol: Symbol,
    timeframe: TimeFrame,
) -> tuple[str, str]:
    if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
        raise TypeError("symbol must be a tradable Symbol.")
    if not isinstance(timeframe, TimeFrame):
        raise TypeError("timeframe must be a TimeFrame.")

    return symbol.value, timeframe.value

def _build_filters(
    *,
    symbol: Symbol | None = None,
    timeframe: TimeFrame | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    group: tuple[str, ...] | None = None,
) -> tuple[list[str], list[object]]:
    if symbol is not None and (
        not isinstance(symbol, Symbol) or symbol is Symbol.NONE
    ):
        raise TypeError("symbol must be a tradable Symbol or None.")

    if timeframe is not None and not isinstance(timeframe, TimeFrame):
        raise TypeError("timeframe must be a TimeFrame or None.")

    if start_date is not None and not isinstance(start_date, datetime):
        raise TypeError("start_date must be a datetime or None.")

    if end_date is not None and not isinstance(end_date, datetime):
        raise TypeError("end_date must be a datetime or None.")

    groups: tuple[str, ...] | None = None
    if group is not None:
        if not isinstance(group, tuple):
            raise TypeError("group must be a tuple of strings or None.")

        normalized_groups: list[str] = []
        for value in group:
            if not isinstance(value, str):
                raise TypeError("Each group value must be a string.")

            value = value.strip()
            if not value:
                raise ValueError("Group values must not be empty.")

            if value not in normalized_groups:
                normalized_groups.append(value)

        groups = tuple(normalized_groups)

    if start_date is not None and end_date is not None:
        try:
            if start_date > end_date:
                raise ValueError("start_date must not be later than end_date.")
        except TypeError as exc:
            raise ValueError(
                "start_date and end_date must use comparable timestamps."
            ) from exc

    conditions: list[str] = []
    params: list[object] = []

    if symbol is not None:
        conditions.append("symbol = ?")
        params.append(symbol.value)

    if timeframe is not None:
        conditions.append("timeframe = ?")
        params.append(timeframe.value)

    if start_date is not None:
        conditions.append("julianday(time) >= julianday(?)")
        params.append(start_date.isoformat())

    if end_date is not None:
        conditions.append("julianday(time) <= julianday(?)")
        params.append(end_date.isoformat())

    if groups is not None:
        if not groups:
            conditions.append("0")
        else:
            placeholders = ", ".join("?" for _ in groups)
            conditions.append(f"group_name IN ({placeholders})")
            params.extend(groups)

    return conditions, params

def _closure_from_row(row: sqlite3.Row) -> CandleClosure:
    from Assets.Logics.candle_closure import CandleClosure

    interaction_id = _canonical_interaction_id(str(row["interaction_id"]))
    stored_group = str(row["group_name"])
    group = (
        get_group_by_id(interaction_id)
        if stored_group == "others"
        else stored_group
    )

    return CandleClosure(
        id=int(row["id"]),
        symbol=Symbol(row["symbol"]),
        timeframe=TimeFrame(row["timeframe"]),
        time=datetime.fromisoformat(row["time"]),
        geometry_id=str(row["geometry_id"]),
        interaction_id=interaction_id,
        group=group,
        previous_range=row["previous_range"],
        high_vs_previous_high=row["high_vs_previous_high"],
        low_vs_previous_low=row["low_vs_previous_low"],
        close_vs_previous_high=row["close_vs_previous_high"],
        close_vs_previous_low=row["close_vs_previous_low"],
        open_vs_previous_high=row["open_vs_previous_high"],
        open_vs_previous_low=row["open_vs_previous_low"],
    )


class CandleClosureDB:
    """Database operations for candle closure records."""

    _TABLE = "candle_closures"
    _SELECT_COLUMNS = """
        id, symbol, timeframe, time, geometry_id, interaction_id, group_name,
        previous_range, high_vs_previous_high, low_vs_previous_low,
        close_vs_previous_high, close_vs_previous_low,
        open_vs_previous_high, open_vs_previous_low
    """

    @staticmethod
    def init_db() -> None:
        _create_tables()

    @classmethod
    def save_many(cls, closures: Sequence[CandleClosure]) -> int:
        if not closures:
            return 0

        values: list[tuple[object, ...]] = []

        for closure in closures:
            if not isinstance(closure.symbol, Symbol):
                raise TypeError("Each closure must have a Symbol.")
            if not isinstance(closure.timeframe, TimeFrame):
                raise TypeError("Each closure must have a TimeFrame.")
            if not isinstance(closure.time, datetime):
                raise TypeError("Each closure must have a datetime time.")

            values.append(
                (
                    closure.symbol.value,
                    closure.timeframe.value,
                    closure.time.isoformat(),
                    closure.geometry_id,
                    _canonical_interaction_id(closure.interaction_id),
                    closure.group,
                    closure.previous_range,
                    closure.high_vs_previous_high,
                    closure.low_vs_previous_low,
                    closure.close_vs_previous_high,
                    closure.close_vs_previous_low,
                    closure.open_vs_previous_high,
                    closure.open_vs_previous_low,
                )
            )

        _create_tables()

        with _connection() as connection:
            before = connection.total_changes
            connection.executemany(
                f"""
                INSERT INTO {cls._TABLE} (
                    symbol, timeframe, time, geometry_id, interaction_id,
                    group_name, previous_range, high_vs_previous_high,
                    low_vs_previous_low, close_vs_previous_high,
                    close_vs_previous_low, open_vs_previous_high,
                    open_vs_previous_low
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (symbol, timeframe, time) DO UPDATE SET
                    geometry_id = excluded.geometry_id,
                    interaction_id = excluded.interaction_id,
                    group_name = excluded.group_name,
                    previous_range = excluded.previous_range,
                    high_vs_previous_high = excluded.high_vs_previous_high,
                    low_vs_previous_low = excluded.low_vs_previous_low,
                    close_vs_previous_high = excluded.close_vs_previous_high,
                    close_vs_previous_low = excluded.close_vs_previous_low,
                    open_vs_previous_high = excluded.open_vs_previous_high,
                    open_vs_previous_low = excluded.open_vs_previous_low
                """,
                values,
            )
            return connection.total_changes - before

    @classmethod
    def get(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
        time: datetime,
    ) -> CandleClosure | None:
        symbol_value, timeframe_value = _validate_market(symbol, timeframe)
        if not isinstance(time, datetime):
            raise TypeError("time must be a datetime.")

        _create_tables()

        with _connection() as connection:
            row = connection.execute(
                f"""
                SELECT {cls._SELECT_COLUMNS}
                FROM {cls._TABLE}
                WHERE symbol = ?
                  AND timeframe = ?
                  AND julianday(time) = julianday(?)
                """,
                (symbol_value, timeframe_value, time.isoformat()),
            ).fetchone()

        return _closure_from_row(row) if row is not None else None

    @classmethod
    def get_last(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
    ) -> CandleClosure | None:
        symbol_value, timeframe_value = _validate_market(symbol, timeframe)
        _create_tables()

        with _connection() as connection:
            row = connection.execute(
                f"""
                SELECT {cls._SELECT_COLUMNS}
                FROM {cls._TABLE}
                WHERE symbol = ? AND timeframe = ?
                ORDER BY julianday(time) DESC, id DESC
                LIMIT 1
                """,
                (symbol_value, timeframe_value),
            ).fetchone()

        return _closure_from_row(row) if row is not None else None

    @classmethod
    def get_all(
        cls,
        symbol: Symbol | None = None,
        timeframe: TimeFrame | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        group: tuple[str,...] | None = None,
    ) -> list[CandleClosure]:
        conditions, params = _build_filters(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            group=group,
        )
        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        _create_tables()

        with _connection() as connection:
            rows = connection.execute(
                f"""
                SELECT {cls._SELECT_COLUMNS}
                FROM {cls._TABLE}
                {where_sql}
                ORDER BY julianday(time), symbol, timeframe, id
                """,
                params,
            ).fetchall()

        return [_closure_from_row(row) for row in rows]

    @classmethod
    def get_all_interaction_ids(
        cls,
        symbol: Symbol | None = None,
        timeframe: TimeFrame | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[str]:
        conditions, params = _build_filters(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
        )
        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        _create_tables()

        with _connection() as connection:
            rows = connection.execute(
                f"""
                SELECT DISTINCT interaction_id
                FROM {cls._TABLE}
                {where_sql}
                """,
                params,
            ).fetchall()

        return sorted(
            {
                _canonical_interaction_id(str(row["interaction_id"]))
                for row in rows
            }
        )

    @classmethod
    def get_interaction_frequencies(
        cls,
        symbol: Symbol | None = None,
        timeframe: TimeFrame | None = None,
    ) -> tuple[tuple[tuple[str, int], ...], int]:
        conditions, params = _build_filters(
            symbol=symbol,
            timeframe=timeframe,
        )
        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        _create_tables()

        with _connection() as connection:
            rows = connection.execute(
                f"""
                SELECT interaction_id, COUNT(*) AS occurrence_count
                FROM {cls._TABLE}
                {where_sql}
                GROUP BY interaction_id
                """,
                params,
            ).fetchall()

        counts: dict[str, int] = {}
        for row in rows:
            interaction_id = _canonical_interaction_id(
                str(row["interaction_id"])
            )
            counts[interaction_id] = (
                counts.get(interaction_id, 0)
                + int(row["occurrence_count"])
            )

        frequencies = tuple(
            sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        )
        return frequencies, sum(count for _, count in frequencies)

    @classmethod
    def get_interaction_group_frequencies(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
    ) -> tuple[tuple[tuple[str, int], ...], int]:
        conditions, params = _build_filters(
            symbol=symbol,
            timeframe=timeframe,
        )
        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        _create_tables()

        with _connection() as connection:
            rows = connection.execute(
                f"""
                SELECT group_name, COUNT(*) AS occurrence_count
                FROM {cls._TABLE}
                {where_sql}
                GROUP BY group_name
                """,
                params,
            ).fetchall()

        frequencies = tuple(
            sorted(
                (
                    (str(row["group_name"]), int(row["occurrence_count"]))
                    for row in rows
                ),
                key=lambda item: (-item[1], item[0]),
            )
        )
        total = sum(count for _, count in frequencies)
        return frequencies, total
    @classmethod
    def delete(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
        time: datetime,
    ) -> None:
        symbol_value, timeframe_value = _validate_market(symbol, timeframe)
        if not isinstance(time, datetime):
            raise TypeError("time must be a datetime.")

        _create_tables()

        with _connection() as connection:
            connection.execute(
                f"""
                DELETE FROM {cls._TABLE}
                WHERE symbol = ?
                  AND timeframe = ?
                  AND julianday(time) = julianday(?)
                """,
                (symbol_value, timeframe_value, time.isoformat()),
            )
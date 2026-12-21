# Assets/Data/Helpers/candle_relationship.py

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime

from Assets.Config.db_path import CANDLE_RELATIONSHIP_DB_PATH
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle_relationship import CandleRelationshipRecord


class CandleRelationshipStore:
    """Persist and retrieve unified candle-pair relationship observations."""

    _TABLE = "candle_relationships"

    @classmethod
    @contextmanager
    def _connection(cls) -> Iterator[sqlite3.Connection]:
        CANDLE_RELATIONSHIP_DB_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        connection = sqlite3.connect(
            CANDLE_RELATIONSHIP_DB_PATH,
            timeout=30,
        )
        connection.row_factory = sqlite3.Row

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @classmethod
    def _create_table(cls) -> None:
        with cls._connection() as connection:
            connection.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {cls._TABLE} (
                    left_symbol TEXT NOT NULL,
                    right_symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    "time" TEXT NOT NULL,
                    left_trend TEXT NOT NULL,
                    right_trend TEXT NOT NULL,

                    high_smt_symbol TEXT,
                    high_smt_close_through INTEGER
                        CHECK (high_smt_close_through IN (0, 1)),

                    low_smt_symbol TEXT,
                    low_smt_close_through INTEGER
                        CHECK (low_smt_close_through IN (0, 1)),

                    CHECK (
                        (high_smt_symbol IS NULL
                         AND high_smt_close_through IS NULL)
                        OR
                        (high_smt_symbol IS NOT NULL
                         AND high_smt_close_through IN (0, 1))
                    ),
                    CHECK (
                        (low_smt_symbol IS NULL
                         AND low_smt_close_through IS NULL)
                        OR
                        (low_smt_symbol IS NOT NULL
                         AND low_smt_close_through IN (0, 1))
                    ),

                    UNIQUE (
                        left_symbol,
                        right_symbol,
                        timeframe,
                        "time"
                    )
                )
                """
            )

    @staticmethod
    def _validate_query(
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
    ) -> None:
        if not isinstance(symbols, tuple) or len(symbols) != 2:
            raise TypeError("symbols must be a tuple containing two Symbols.")

        left_symbol, right_symbol = symbols

        if not isinstance(left_symbol, Symbol):
            raise TypeError("The first symbol must be a Symbol.")
        if not isinstance(right_symbol, Symbol):
            raise TypeError("The second symbol must be a Symbol.")
        if left_symbol is Symbol.NONE or right_symbol is Symbol.NONE:
            raise ValueError("Relationship symbols must be tradable.")
        if left_symbol is right_symbol:
            raise ValueError("The paired symbols must be distinct.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

    @staticmethod
    def _time_value(value: datetime) -> str:
        if not isinstance(value, datetime):
            raise TypeError("time must be a datetime.")
        return value.isoformat()

    @staticmethod
    def _record_values(
        record: CandleRelationshipRecord,
    ) -> tuple[object, ...]:
        return (
            record.left_symbol.value,
            record.right_symbol.value,
            record.timeframe.value,
            record.time.isoformat(),
            record.left_trend.value,
            record.right_trend.value,
            (
                record.high_smt_symbol.value
                if record.high_smt_symbol is not None
                else None
            ),
            (
                int(record.high_smt_close_through)
                if record.high_smt_close_through is not None
                else None
            ),
            (
                record.low_smt_symbol.value
                if record.low_smt_symbol is not None
                else None
            ),
            (
                int(record.low_smt_close_through)
                if record.low_smt_close_through is not None
                else None
            ),
        )

    @staticmethod
    def _record_from_row(row: sqlite3.Row) -> CandleRelationshipRecord:
        return CandleRelationshipRecord(
            left_symbol=Symbol(row["left_symbol"]),
            right_symbol=Symbol(row["right_symbol"]),
            timeframe=TimeFrame(row["timeframe"]),
            time=datetime.fromisoformat(row["time"]),
            left_trend=Direction(row["left_trend"]),
            right_trend=Direction(row["right_trend"]),
            high_smt_symbol=(
                Symbol(row["high_smt_symbol"])
                if row["high_smt_symbol"] is not None
                else None
            ),
            high_smt_close_through=(
                bool(row["high_smt_close_through"])
                if row["high_smt_close_through"] is not None
                else None
            ),
            low_smt_symbol=(
                Symbol(row["low_smt_symbol"])
                if row["low_smt_symbol"] is not None
                else None
            ),
            low_smt_close_through=(
                bool(row["low_smt_close_through"])
                if row["low_smt_close_through"] is not None
                else None
            ),
        )
    @classmethod
    def save_many(
        cls,
        *,
        records: Sequence[CandleRelationshipRecord],
    ) -> int:
        """Insert or refresh relationship rows, keyed by pair and timestamp."""
        if any(
            not isinstance(record, CandleRelationshipRecord)
            for record in records
        ):
            raise TypeError(
                "records must contain only CandleRelationshipRecord objects."
            )

        if not records:
            return 0

        cls._create_table()
        values = [cls._record_values(record) for record in records]

        with cls._connection() as connection:
            previous_changes = connection.total_changes
            connection.executemany(
                f"""
                INSERT INTO {cls._TABLE} (
                    left_symbol,
                    right_symbol,
                    timeframe,
                    "time",
                    left_trend,
                    right_trend,
                    high_smt_symbol,
                    high_smt_close_through,
                    low_smt_symbol,
                    low_smt_close_through
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (
                    left_symbol,
                    right_symbol,
                    timeframe,
                    "time"
                ) DO UPDATE SET
                    left_trend = excluded.left_trend,
                    right_trend = excluded.right_trend,
                    high_smt_symbol = excluded.high_smt_symbol,
                    high_smt_close_through =
                        excluded.high_smt_close_through,
                    low_smt_symbol = excluded.low_smt_symbol,
                    low_smt_close_through =
                        excluded.low_smt_close_through
                """,
                values,
            )
            return connection.total_changes - previous_changes

    @classmethod
    def get_last_time(
        cls,
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
    ) -> datetime | None:
        """Return the latest stored pair timestamp for the scan cursor."""
        cls._validate_query(symbols, timeframe)
        cls._create_table()
        left_symbol, right_symbol = symbols

        with cls._connection() as connection:
            row = connection.execute(
                f"""
                SELECT "time"
                FROM {cls._TABLE}
                WHERE left_symbol = ?
                  AND right_symbol = ?
                  AND timeframe = ?
                ORDER BY julianday("time") DESC
                LIMIT 1
                """,
                (
                    left_symbol.value,
                    right_symbol.value,
                    timeframe.value,
                ),
            ).fetchone()

        return None if row is None else datetime.fromisoformat(row[0])

    @classmethod
    def get_by_time(
        cls,
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        time: datetime,
    ) -> CandleRelationshipRecord | None:
        """Get the unified relationship row for one aligned candle timestamp."""
        cls._validate_query(symbols, timeframe)
        time_value = cls._time_value(time)
        cls._create_table()
        left_symbol, right_symbol = symbols

        with cls._connection() as connection:
            row = connection.execute(
                f"""
                SELECT
                    left_symbol,
                    right_symbol,
                    timeframe,
                    "time",
                    left_trend,
                    right_trend,
                    high_smt_symbol,
                    high_smt_close_through,
                    low_smt_symbol,
                    low_smt_close_through
                FROM {cls._TABLE}
                WHERE left_symbol = ?
                  AND right_symbol = ?
                  AND timeframe = ?
                  AND "time" = ?
                """,
                (
                    left_symbol.value,
                    right_symbol.value,
                    timeframe.value,
                    time_value,
                ),
            ).fetchone()

        return None if row is None else cls._record_from_row(row)

    @classmethod
    def get_recent(
        cls,
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        limit: int = 200,
    ) -> tuple[tuple[CandleRelationshipRecord, ...], int]:
        """Return newest pair observations and the total matching count."""
        cls._validate_query(symbols, timeframe)

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer.")

        cls._create_table()
        left_symbol, right_symbol = symbols
        query_params = (
            left_symbol.value,
            right_symbol.value,
            timeframe.value,
        )

        with cls._connection() as connection:
            total = int(
                connection.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM {cls._TABLE}
                    WHERE left_symbol = ?
                      AND right_symbol = ?
                      AND timeframe = ?
                    """,
                    query_params,
                ).fetchone()[0]
            )

            rows = connection.execute(
                f"""
                SELECT
                    left_symbol,
                    right_symbol,
                    timeframe,
                    "time",
                    left_trend,
                    right_trend,
                    high_smt_symbol,
                    high_smt_close_through,
                    low_smt_symbol,
                    low_smt_close_through
                FROM {cls._TABLE}
                WHERE left_symbol = ?
                  AND right_symbol = ?
                  AND timeframe = ?
                ORDER BY julianday("time") DESC
                LIMIT ?
                """,
                (*query_params, limit),
            ).fetchall()

        records = tuple(cls._record_from_row(row) for row in rows)
        return records, total
    @classmethod
    def get_recent_events(
        cls,
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        limit: int = 200,
    ) -> tuple[tuple[CandleRelationshipRecord, ...], int]:
        """Return newest pair rows containing an SMT or PSP event."""
        cls._validate_query(symbols, timeframe)

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer.")

        cls._create_table()
        left_symbol, right_symbol = symbols
        query_params = (
            left_symbol.value,
            right_symbol.value,
            timeframe.value,
        )

        event_filter = """
            AND (
                high_smt_symbol IS NOT NULL
                OR low_smt_symbol IS NOT NULL
                OR (
                    left_trend <> 'NONE'
                    AND right_trend <> 'NONE'
                    AND left_trend <> right_trend
                )
            )
        """

        with cls._connection() as connection:
            total = int(
                connection.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM {cls._TABLE}
                    WHERE left_symbol = ?
                      AND right_symbol = ?
                      AND timeframe = ?
                    {event_filter}
                    """,
                    query_params,
                ).fetchone()[0]
            )

            rows = connection.execute(
                f"""
                SELECT
                    left_symbol,
                    right_symbol,
                    timeframe,
                    "time",
                    left_trend,
                    right_trend,
                    high_smt_symbol,
                    high_smt_close_through,
                    low_smt_symbol,
                    low_smt_close_through
                FROM {cls._TABLE}
                WHERE left_symbol = ?
                  AND right_symbol = ?
                  AND timeframe = ?
                {event_filter}
                ORDER BY julianday("time") DESC
                LIMIT ?
                """,
                (*query_params, limit),
            ).fetchall()

        records = tuple(cls._record_from_row(row) for row in rows)
        return records, total
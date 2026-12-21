from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock
from typing import ClassVar

from Assets.Config.db_path import POI_MITIGATION_DB_PATH
from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.poi_mitigation import POIMitigation


class POIMitigationDB:
    """Persist and query first-touch events for POIs."""

    _initialized: ClassVar[bool] = False
    _init_lock: ClassVar[Lock] = Lock()

    @classmethod
    @contextmanager
    def _connection(cls) -> Iterator[sqlite3.Connection]:
        POI_MITIGATION_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(POI_MITIGATION_DB_PATH, timeout=30)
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
    def _utc_key(value: datetime) -> str:
        if not isinstance(value, datetime):
            raise TypeError("Timestamp must be a datetime.")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Mitigation timestamps must be timezone-aware.")

        return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

    @classmethod
    def _create_table(cls) -> None:
        """Create the table, backfill the UTC key, and add query indexes once."""
        if cls._initialized:
            return

        with cls._init_lock:
            if cls._initialized:
                return

            with cls._connection() as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS poi_mitigations
                    (
                        poi_id          INTEGER PRIMARY KEY,
                        symbol          TEXT NOT NULL,
                        poi_type        TEXT NOT NULL,
                        poi_timeframe   TEXT NOT NULL,
                        candle_time     TEXT NOT NULL,
                        candle_time_utc TEXT
                    )
                    """
                )

                columns = {
                    str(row["name"])
                    for row in connection.execute(
                        "PRAGMA table_info(poi_mitigations)"
                    ).fetchall()
                }

                if "candle_time_utc" not in columns:
                    connection.execute(
                        "ALTER TABLE poi_mitigations "
                        "ADD COLUMN candle_time_utc TEXT"
                    )

                # Populate the new sortable key for existing NY timestamps.
                old_rows = connection.execute(
                    """
                    SELECT poi_id, candle_time
                    FROM poi_mitigations
                    WHERE candle_time_utc IS NULL
                    """
                ).fetchall()

                connection.executemany(
                    """
                    UPDATE poi_mitigations
                    SET candle_time_utc = ?
                    WHERE poi_id = ?
                    """,
                    (
                        (
                            cls._utc_key(datetime.fromisoformat(row["candle_time"])),
                            int(row["poi_id"]),
                        )
                        for row in old_rows
                    ),
                )

                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_mitigation_scope_utc_time
                    ON poi_mitigations (
                        symbol,
                        poi_timeframe,
                        candle_time_utc
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_mitigation_symbol_utc_time
                    ON poi_mitigations (symbol, candle_time_utc)
                    """
                )

            cls._initialized = True

    @staticmethod
    def _validate_symbol(symbol: Symbol) -> None:
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")

    @staticmethod
    def _validate_datetime(value: datetime, name: str) -> None:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} must be a datetime.")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware.")

    @classmethod
    def _validate_window(
        cls,
        start_time: datetime,
        end_time: datetime,
    ) -> None:
        cls._validate_datetime(start_time, "start_time")
        cls._validate_datetime(end_time, "end_time")

        try:
            if start_time >= end_time:
                raise ValueError("start_time must be earlier than end_time.")
        except TypeError as exc:
            raise ValueError("Window timestamps must be comparable.") from exc

    @staticmethod
    def _from_row(row: sqlite3.Row) -> POIMitigation:
        return POIMitigation(
            poi_id=int(row["poi_id"]),
            symbol=Symbol(row["symbol"]),
            poi_type=POIType(row["poi_type"]),
            poi_tf=TimeFrame(row["poi_timeframe"]),
            candle_time=datetime.fromisoformat(row["candle_time"]),
        )

    @classmethod
    def save_many(cls, events: Sequence[POIMitigation]) -> int:
        """Save first-touch events, ignoring POIs that already have an event."""
        if not events:
            return 0
        if any(not isinstance(event, POIMitigation) for event in events):
            raise TypeError("events must contain only POIMitigation objects.")

        cls._create_table()

        values = []
        for event in events:
            cls._validate_symbol(event.symbol)
            values.append(
                (
                    event.poi_id,
                    event.symbol.value,
                    event.poi_type.value,
                    event.poi_tf.value,
                    event.candle_time.isoformat(),
                    cls._utc_key(event.candle_time),
                )
            )

        with cls._connection() as connection:
            before = connection.total_changes
            connection.executemany(
                """
                INSERT INTO poi_mitigations (
                    poi_id,
                    symbol,
                    poi_type,
                    poi_timeframe,
                    candle_time,
                    candle_time_utc
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (poi_id) DO NOTHING
                """,
                values,
            )
            return connection.total_changes - before

    @classmethod
    def is_mitigated(cls, poi_id: int) -> bool:
        if isinstance(poi_id, bool) or not isinstance(poi_id, int):
            raise TypeError("poi_id must be an integer.")
        if poi_id <= 0:
            raise ValueError("poi_id must be positive.")

        cls._create_table()

        with cls._connection() as connection:
            row = connection.execute(
                """
                SELECT 1
                FROM poi_mitigations
                WHERE poi_id = ?
                LIMIT 1
                """,
                (poi_id,),
            ).fetchone()

        return row is not None

    @classmethod
    def get_unique_poi_ids(
            cls,
            *,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
            types: Sequence[POIType] | POIType | None = None,
    ) -> set[int]:
        if symbol is not None:
            cls._validate_symbol(symbol)
        if timeframe is not None and not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame or None.")

        if types is None:
            requested_types: tuple[POIType, ...] = ()
        elif isinstance(types, POIType):
            requested_types = (types,)
        elif isinstance(types, Sequence) and not isinstance(types, (str, bytes)):
            requested_types = tuple(types)
        else:
            raise TypeError("types must be a POIType, a sequence of POIType values, or None.")

        if any(not isinstance(poi_type, POIType) for poi_type in requested_types):
            raise TypeError("types must contain only POIType values.")

        # SWING is a selector, so query its stored high and low types.
        expanded_types: list[POIType] = []
        for poi_type in requested_types:
            if poi_type is POIType.SWING:
                expanded_types.extend((POIType.SWING_HIGH, POIType.SWING_LOW))
            else:
                expanded_types.append(poi_type)

        requested_types = tuple(dict.fromkeys(expanded_types))
        if types is not None and not requested_types:
            return set()

        clauses: list[str] = []
        params: list[object] = []

        if symbol is not None:
            clauses.append("symbol = ?")
            params.append(symbol.value)

        if timeframe is not None:
            clauses.append("poi_timeframe = ?")
            params.append(timeframe.value)

        if types is not None:
            placeholders = ", ".join("?" for _ in requested_types)
            clauses.append(f"poi_type IN ({placeholders})")
            params.extend(poi_type.value for poi_type in requested_types)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        cls._create_table()

        with cls._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT poi_id
                FROM poi_mitigations
                {where_sql}
                """,
                params,
            ).fetchall()

        return {int(row["poi_id"]) for row in rows}


    @classmethod
    def get_by_poi_id(cls, poi_id: int) -> POIMitigation | None:
        if isinstance(poi_id, bool) or not isinstance(poi_id, int):
            raise TypeError("poi_id must be an integer.")
        if poi_id <= 0:
            raise ValueError("poi_id must be positive.")

        cls._create_table()

        with cls._connection() as connection:
            row = connection.execute(
                """
                SELECT poi_id, symbol, poi_type, poi_timeframe, candle_time
                FROM poi_mitigations
                WHERE poi_id = ?
                """,
                (poi_id,),
            ).fetchone()

        return cls._from_row(row) if row is not None else None

    @classmethod
    def _get(
        cls,
        where_clauses: Sequence[str],
        params: Sequence[object],
    ) -> tuple[POIMitigation, ...]:
        cls._create_table()
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        with cls._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT poi_id, symbol, poi_type, poi_timeframe, candle_time
                FROM poi_mitigations
                {where_sql}
                ORDER BY candle_time_utc
                """,
                params,
            ).fetchall()

        return tuple(cls._from_row(row) for row in rows)

    @classmethod
    def get_by_symbol(
            cls,
            symbol: Symbol,
            *,
            timeframe: tuple[TimeFrame, ...] | None = None,
    ) -> tuple[POIMitigation, ...]:
        cls._validate_symbol(symbol)

        clauses = ["symbol = ?"]
        params: list[object] = [symbol.value]

        if timeframe is not None:
            if not isinstance(timeframe, tuple):
                raise TypeError("timeframe must be a tuple of TimeFrame values or None.")
            if any(not isinstance(tf, TimeFrame) for tf in timeframe):
                raise TypeError("timeframe must contain only TimeFrame values.")
            if not timeframe:
                return ()

            timeframes = tuple(dict.fromkeys(timeframe))
            placeholders = ", ".join("?" for _ in timeframes)
            clauses.append(f"poi_timeframe IN ({placeholders})")
            params.extend(tf.value for tf in timeframes)

        return cls._get(clauses, params)

    @classmethod
    def get_by_timeframe(
        cls,
        timeframe: TimeFrame,
        *,
        symbol: Symbol | None = None,
    ) -> tuple[POIMitigation, ...]:
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

        clauses = ["poi_timeframe = ?"]
        params: list[object] = [timeframe.value]

        if symbol is not None:
            cls._validate_symbol(symbol)
            clauses.append("symbol = ?")
            params.append(symbol.value)

        return cls._get(clauses, params)

    @classmethod
    def get_by_time(
        cls,
        m1_time: datetime,
        symbol: Symbol | None = None,
        timeframe: TimeFrame | None = None,
    ) -> tuple[POIMitigation, ...]:
        cls._validate_datetime(m1_time, "m1_time")
        clauses = ["candle_time_utc = ?"]
        params: list[object] = [cls._utc_key(m1_time)]

        if symbol is not None:
            cls._validate_symbol(symbol)
            clauses.append("symbol = ?")
            params.append(symbol.value)

        if timeframe is not None:
            if not isinstance(timeframe, TimeFrame):
                raise TypeError("timeframe must be a TimeFrame or None.")
            clauses.append("poi_timeframe = ?")
            params.append(timeframe.value)

        return cls._get(clauses, params)

    @classmethod
    def get_by_time_range(
            cls,
            m1_start_time: datetime,
            m1_end_time: datetime,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | tuple[TimeFrame, ...] | None = None,
    ) -> tuple[POIMitigation, ...]:
        """Return events in the inclusive M1 time range."""
        cls._validate_window(m1_start_time, m1_end_time)

        if symbol is not None:
            cls._validate_symbol(symbol)

        if timeframe is None:
            timeframes = None
        elif isinstance(timeframe, TimeFrame):
            timeframes = (timeframe,)
        elif isinstance(timeframe, tuple):
            if any(not isinstance(value, TimeFrame) for value in timeframe):
                raise TypeError("timeframe must contain only TimeFrame values.")
            timeframes = tuple(dict.fromkeys(timeframe))
            if not timeframes:
                return ()
        else:
            raise TypeError(
                "timeframe must be a TimeFrame, a tuple of TimeFrame values, or None."
            )

        clauses = [
            "candle_time_utc >= ?",
            "candle_time_utc <= ?",
        ]
        params: list[object] = [
            cls._utc_key(m1_start_time),
            cls._utc_key(m1_end_time),
        ]

        if symbol is not None:
            clauses.append("symbol = ?")
            params.append(symbol.value)

        if timeframes is not None:
            placeholders = ", ".join("?" for _ in timeframes)
            clauses.append(f"poi_timeframe IN ({placeholders})")
            params.extend(value.value for value in timeframes)

        return cls._get(clauses, params)


    @classmethod
    def get_for_window(
        cls,
        *,
        symbol: Symbol,
        start_time: datetime,
        end_time: datetime,
        minimum_poi_timeframe: TimeFrame,
    ) -> list[POIMitigation]:
        """Get events in [start_time, end_time) at the minimum TF or higher."""
        cls._validate_symbol(symbol)
        cls._validate_window(start_time, end_time)

        if not isinstance(minimum_poi_timeframe, TimeFrame):
            raise TypeError("minimum_poi_timeframe must be a TimeFrame.")

        timeframes = tuple(TimeFrame)
        minimum_rank = timeframes.index(minimum_poi_timeframe)
        allowed_timeframes = timeframes[minimum_rank:]
        placeholders = ", ".join("?" for _ in allowed_timeframes)

        clauses = [
            "symbol = ?",
            "candle_time_utc >= ?",
            "candle_time_utc < ?",
            f"poi_timeframe IN ({placeholders})",
        ]
        params: list[object] = [
            symbol.value,
            cls._utc_key(start_time),
            cls._utc_key(end_time),
            *(timeframe.value for timeframe in allowed_timeframes),
        ]

        return list(cls._get(clauses, params))

    @classmethod
    def get_window(
            cls,
            *,
            symbol: Symbol,
            start_time: datetime,
            end_time: datetime,
            timeframe: TimeFrame | tuple[TimeFrame, ...] | None = None,
            poi_type: POIType | None = None,
            limit: int | None = 200,
            offset: int = 0,
    ) -> tuple[tuple[POIMitigation, ...], int]:
        """Return filtered mitigation events and the total matching count."""
        cls._validate_symbol(symbol)
        cls._validate_window(start_time, end_time)

        if timeframe is None:
            timeframes = None
        elif isinstance(timeframe, TimeFrame):
            timeframes = (timeframe,)
        elif isinstance(timeframe, tuple):
            if any(not isinstance(value, TimeFrame) for value in timeframe):
                raise TypeError("timeframe must contain only TimeFrame values.")
            timeframes = tuple(dict.fromkeys(timeframe))
        else:
            raise TypeError(
                "timeframe must be a TimeFrame, a tuple of TimeFrame values, or None."
            )

        if poi_type is not None and not isinstance(poi_type, POIType):
            raise TypeError("poi_type must be a POIType or None.")
        if poi_type is POIType.SWING:
            raise ValueError("SWING is a selector; choose SWING_HIGH or SWING_LOW.")

        if limit is not None and (
                isinstance(limit, bool)
                or not isinstance(limit, int)
                or not 1 <= limit <= 500
        ):
            raise ValueError("limit must be None or an integer from 1 to 500.")

        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer.")

        if timeframes == ():
            return (), 0

        clauses = [
            "symbol = ?",
            "candle_time_utc >= ?",
            "candle_time_utc <= ?",
        ]
        params: list[object] = [
            symbol.value,
            cls._utc_key(start_time),
            cls._utc_key(end_time),
        ]

        if timeframes is not None:
            placeholders = ", ".join("?" for _ in timeframes)
            clauses.append(f"poi_timeframe IN ({placeholders})")
            params.extend(value.value for value in timeframes)

        if poi_type is not None:
            clauses.append("poi_type = ?")
            params.append(poi_type.value)

        where_sql = " AND ".join(clauses)
        cls._create_table()

        with cls._connection() as connection:
            total = int(
                connection.execute(
                    f"SELECT COUNT(*) FROM poi_mitigations WHERE {where_sql}",
                    params,
                ).fetchone()[0]
            )

            query = f"""
                SELECT poi_id, symbol, poi_type, poi_timeframe, candle_time
                FROM poi_mitigations
                WHERE {where_sql}
                ORDER BY candle_time_utc DESC, poi_id DESC
            """
            query_params = list(params)

            if limit is not None:
                query += " LIMIT ? OFFSET ?"
                query_params.extend((limit, offset))
            elif offset:
                # SQLite requires LIMIT when OFFSET is present.
                query += " LIMIT -1 OFFSET ?"
                query_params.append(offset)

            rows = connection.execute(query, query_params).fetchall()

        return tuple(cls._from_row(row) for row in rows), total

    @classmethod
    def get_latest_candle_time(
        cls,
        symbol: Symbol,
        *,
        timeframe: TimeFrame | None = None,
        poi_types: Sequence[POIType] | POIType | None = None,
    ) -> datetime | None:
        """Return the latest mitigation timestamp in the requested scope."""
        cls._validate_symbol(symbol)
        clauses = ["symbol = ?"]
        params: list[object] = [symbol.value]

        if timeframe is not None:
            if not isinstance(timeframe, TimeFrame):
                raise TypeError("timeframe must be a TimeFrame or None.")
            clauses.append("poi_timeframe = ?")
            params.append(timeframe.value)

        if poi_types is not None:
            if isinstance(poi_types, POIType):
                requested_types = (poi_types,)
            else:
                if (
                    isinstance(poi_types, (str, bytes))
                    or not isinstance(poi_types, Sequence)
                ):
                    raise TypeError(
                        "poi_types must be a POIType or a sequence of POIType values."
                    )
                requested_types = tuple(poi_types)

            if any(not isinstance(item, POIType) for item in requested_types):
                raise TypeError("poi_types must contain only POIType values.")

            expanded_types: list[POIType] = []
            for item in requested_types:
                if item.is_swing:
                    expanded_types.extend(
                        (POIType.SWING_HIGH, POIType.SWING_LOW)
                    )
                else:
                    expanded_types.append(item)

            normalized_types = tuple(dict.fromkeys(expanded_types))
            if not normalized_types:
                return None

            placeholders = ", ".join("?" for _ in normalized_types)
            clauses.append(f"poi_type IN ({placeholders})")
            params.extend(item.value for item in normalized_types)

        cls._create_table()

        with cls._connection() as connection:
            row = connection.execute(
                f"""
                SELECT candle_time
                FROM poi_mitigations
                WHERE {' AND '.join(clauses)}
                ORDER BY candle_time_utc DESC
                LIMIT 1
                """,
                params,
            ).fetchone()

        return datetime.fromisoformat(row["candle_time"]) if row else None
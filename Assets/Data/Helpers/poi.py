from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from Assets.Config.db_path import POI_DB_PATH
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame

if TYPE_CHECKING:
    from Assets.Logics.poi import POI


class POIDB:
    """SQLite persistence for POIs."""

    _SELECT_COLUMNS = """
        id,
        type,
        symbol,
        timeframe,
        start_time,
        end_time,
        upper_price,
        lower_price,
        open_price,
        close_price,
        trend
    """

    @staticmethod
    def _db_path() -> Path:
        return Path(POI_DB_PATH)

    @staticmethod
    def _as_new_york(value: datetime) -> datetime:
        new_york = ZoneInfo("America/New_York")

        if value.tzinfo is None:
            return value.replace(tzinfo=new_york)

        return value.astimezone(new_york)

    @classmethod
    def _utc_iso(cls, value: datetime) -> str:
        return cls._as_new_york(value).astimezone(timezone.utc).isoformat()

    @classmethod
    @contextmanager
    def _connection(cls) -> Iterator[sqlite3.Connection]:
        db_path = cls._db_path()
        db_path.parent.mkdir(parents=True, exist_ok=True)

        connection = sqlite3.connect(db_path)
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
                """
                CREATE TABLE IF NOT EXISTS pois
                (
                    id                INTEGER PRIMARY KEY AUTOINCREMENT,
                    type              TEXT NOT NULL,
                    symbol            TEXT NOT NULL,
                    timeframe         TEXT NOT NULL,
                    start_time        TEXT NOT NULL,
                    end_time          TEXT NOT NULL,
                    end_time_utc      TEXT NOT NULL,
                    upper_price       REAL NOT NULL,
                    lower_price       REAL NOT NULL,
                    open_price        REAL,
                    close_price       REAL,
                    trend             TEXT NOT NULL,

                    UNIQUE (
                        type,
                        symbol,
                        timeframe,
                        start_time,
                        end_time,
                        trend
                    )
                )
                """
            )

            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(pois)"
                ).fetchall()
            }

            required_columns = {
                "type",
                "symbol",
                "timeframe",
                "start_time",
                "end_time",
                "end_time_utc",
                "upper_price",
                "lower_price",
                "trend"
            }
            missing_columns = required_columns - columns

            if missing_columns:
                raise RuntimeError(
                    "The existing POI table uses an incompatible schema. "
                    "Migrate or rebuild it before using this database logic. "
                    f"Missing columns: {sorted(missing_columns)}"
                )

            if "open_price" not in columns:
                connection.execute(
                    "ALTER TABLE pois ADD COLUMN open_price REAL"
                )

            if "close_price" not in columns:
                connection.execute(
                    "ALTER TABLE pois ADD COLUMN close_price REAL"
                )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                    idx_pois_symbol_timeframe_type_end_utc
                    ON pois (symbol, timeframe, type, end_time_utc)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                    idx_pois_symbol_timeframe_end_utc
                    ON pois (symbol, timeframe, end_time_utc)
                """
            )

    @staticmethod
    def _normalize_types(
            types: Sequence[POIType] | POIType,
    ) -> tuple[POIType, ...]:
        if isinstance(types, POIType):
            requested = (types,)
        else:
            if isinstance(types, (str, bytes)) or not isinstance(types, Sequence):
                raise TypeError(
                    "types must be a POIType or a sequence of POIType values."
                )
            requested = tuple(types)

        if any(not isinstance(poi_type, POIType) for poi_type in requested):
            raise TypeError("types must contain only POIType values.")

        expanded: list[POIType] = []

        for poi_type in requested:
            if poi_type.is_swing:
                expanded.extend(
                    (POIType.SWING_HIGH, POIType.SWING_LOW)
                )
            else:
                expanded.append(poi_type)

        return tuple(dict.fromkeys(expanded))

    @classmethod
    def _from_row(cls, row: sqlite3.Row) -> POI:
        # Local import avoids a circular import: POI delegates persistence here.
        from Assets.Logics.poi import POI

        open_price = row["open_price"]
        close_price = row["close_price"]

        return POI(
            id=int(row["id"]),
            type=POIType(row["type"]),
            symbol=Symbol(row["symbol"]),
            timeframe=TimeFrame(row["timeframe"]),
            start_time=datetime.fromisoformat(row["start_time"]),
            end_time=datetime.fromisoformat(row["end_time"]),
            high_price=float(row["upper_price"]),
            low_price=float(row["lower_price"]),
            open_price=(
                float(open_price)
                if open_price is not None
                else None
            ),
            close_price=(
                float(close_price)
                if close_price is not None
                else None
            ),
            trend=Direction(row["trend"])
        )

    @classmethod
    def save_many(cls, pois: Sequence[POI]) -> int:
        """Save POIs in one transaction and return the inserted-row count."""
        if not pois:
            return 0

        from Assets.Logics.poi import POI

        if any(not isinstance(poi, POI) for poi in pois):
            raise TypeError("save_many expects POI objects.")

        if any(poi.type.is_swing for poi in pois):
            raise ValueError(
                "POIType.SWING is a scan/filter selector and cannot be saved."
            )

        cls._create_table()

        values = [
            (
                poi.type.value,
                poi.symbol.value,
                poi.timeframe.value,
                cls._as_new_york(poi.start_time).isoformat(),
                cls._as_new_york(poi.end_time).isoformat(),
                cls._utc_iso(poi.end_time),
                poi.high_price,
                poi.low_price,
                poi.open_price,
                poi.close_price,
                poi.trend.value,
            )
            for poi in pois
        ]

        with cls._connection() as connection:
            previous_changes = connection.total_changes

            connection.executemany(
                """
                INSERT INTO pois (
                    type,
                    symbol,
                    timeframe,
                    start_time,
                    end_time,
                    end_time_utc,
                    upper_price,
                    lower_price,
                    open_price,
                    close_price,
                    trend

                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (
                    type,
                    symbol,
                    timeframe,
                    start_time,
                    end_time,
                    trend
                )
                DO NOTHING
                """,
                values,
            )

            return connection.total_changes - previous_changes

    @classmethod
    def get(
            cls,
            start_date: datetime | None = None,
            end_date: datetime | None = None,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | tuple[TimeFrame, ...] | None = None,
            types: Sequence[POIType] | POIType | None = None,
            start_inclusive: bool = True,
    ) -> list[POI]:
        """Load POIs using the provided filters."""
        if not isinstance(start_inclusive, bool):
            raise TypeError("start_inclusive must be a bool.")

        if start_date is not None and not isinstance(start_date, datetime):
            raise TypeError("start_date must be a datetime or None.")

        if end_date is not None and not isinstance(end_date, datetime):
            raise TypeError("end_date must be a datetime or None.")

        if symbol is not None and not isinstance(symbol, Symbol):
            raise TypeError("symbol must be a Symbol or None.")

        if timeframe is None:
            timeframes = None
        elif isinstance(timeframe, TimeFrame):
            timeframes = (timeframe,)
        elif isinstance(timeframe, tuple):
            if any(not isinstance(value, TimeFrame) for value in timeframe):
                raise TypeError("timeframe must contain only TimeFrame values.")
            timeframes = tuple(dict.fromkeys(timeframe))
        else:
            raise TypeError("timeframe must be a TimeFrame, a tuple of TimeFrame values, or None.")

        normalized_types = (
            cls._normalize_types(types)
            if types is not None
            else None
        )

        if timeframes == () or normalized_types == ():
            return []

        cls._create_table()

        where_clauses: list[str] = []
        params: list[object] = []

        if start_date is not None:
            operator = ">=" if start_inclusive else ">"
            where_clauses.append(f"end_time_utc {operator} ?")
            params.append(cls._utc_iso(start_date))

        if end_date is not None:
            where_clauses.append("end_time_utc <= ?")
            params.append(cls._utc_iso(end_date))

        if symbol is not None:
            where_clauses.append("symbol = ?")
            params.append(symbol.value)

        if timeframes is not None:
            placeholders = ", ".join("?" for _ in timeframes)
            where_clauses.append(f"timeframe IN ({placeholders})")
            params.extend(value.value for value in timeframes)

        if normalized_types is not None:
            placeholders = ", ".join("?" for _ in normalized_types)
            where_clauses.append(f"type IN ({placeholders})")
            params.extend(poi_type.value for poi_type in normalized_types)

        where_sql = (
            f"WHERE {' AND '.join(where_clauses)}"
            if where_clauses
            else ""
        )

        query = f"""
            SELECT {cls._SELECT_COLUMNS}
            FROM pois
            {where_sql}
            ORDER BY end_time_utc, id
        """

        with cls._connection() as connection:
            rows = connection.execute(query, params).fetchall()

        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_last(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
            types: Sequence[POIType] | POIType | None = None,
            trend: Direction | None = None,
    ) -> POI | None:
        """Return the latest POI matching the supplied filters."""
        cls._create_table()

        where_clauses: list[str] = []
        params: list[object] = []

        if symbol is not None:
            if not isinstance(symbol, Symbol):
                raise TypeError("symbol must be a Symbol or None.")

            where_clauses.append("symbol = ?")
            params.append(symbol.value)

        if timeframe is not None:
            if not isinstance(timeframe, TimeFrame):
                raise TypeError("timeframe must be a TimeFrame or None.")

            where_clauses.append("timeframe = ?")
            params.append(timeframe.value)

        if types is not None:
            normalized_types = cls._normalize_types(types)

            if not normalized_types:
                return None

            placeholders = ", ".join("?" for _ in normalized_types)
            where_clauses.append(f"type IN ({placeholders})")
            params.extend(poi_type.value for poi_type in normalized_types)

        if trend is not None:
            if not isinstance(trend, Direction):
                raise TypeError("trend must be a Direction or None.")

            where_clauses.append("trend = ?")
            params.append(trend.value)

        where_sql = (
            f"WHERE {' AND '.join(where_clauses)}"
            if where_clauses
            else ""
        )

        query = f"""
            SELECT {cls._SELECT_COLUMNS}
            FROM pois
            {where_sql}
            ORDER BY end_time_utc DESC, id DESC
            LIMIT 1
        """

        with cls._connection() as connection:
            row = connection.execute(query, params).fetchone()

        return cls._from_row(row) if row is not None else None

    @classmethod
    def get_by_id(cls, poi_id: int) -> POI:
        if isinstance(poi_id, bool) or not isinstance(poi_id, int):
            raise TypeError("poi_id must be an integer.")
        if poi_id <= 0:
            raise ValueError("poi_id must be positive.")

        cls._create_table()

        query = f"""
            SELECT {cls._SELECT_COLUMNS}
            FROM pois
            WHERE id = ?
        """

        with cls._connection() as connection:
            row = connection.execute(query, (poi_id,)).fetchone()

        if row is None:
            raise LookupError(f"No POI found with id {poi_id}.")

        return cls._from_row(row)

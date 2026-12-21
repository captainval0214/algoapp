from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import TYPE_CHECKING, Iterator

from Assets.Config.db_path import CISD_PATH
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle

if TYPE_CHECKING:
    from Assets.Models.cisd import CISD


class CisdDB:
    _CHUNK_SIZE = 900

    @classmethod
    @contextmanager
    def _connection(cls) -> Iterator[sqlite3.Connection]:
        """Open a database connection and always close it."""
        connection = sqlite3.connect(CISD_PATH)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @classmethod
    def init_db(cls) -> None:
        """Create the CISD table with rally candles stored as JSON."""
        CISD_PATH.parent.mkdir(parents=True, exist_ok=True)

        with cls._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS cisds
                (
                    id           INTEGER PRIMARY KEY,
                    symbol       TEXT NOT NULL,
                    timeframe    TEXT NOT NULL,
                    time         TEXT NOT NULL,
                    direction    TEXT NOT NULL,
                    rallies_json TEXT NOT NULL,
                    UNIQUE (symbol, timeframe, time, direction)
                )
                """
            )

    @classmethod
    def save(
        cls,
        cisd: CISD,
        symbol: Symbol,
        timeframe: TimeFrame,
    ) -> None:
        """Save one CISD if it is not already stored."""
        cls.save_many((cisd,), symbol=symbol, timeframe=timeframe)

    @classmethod
    def save_many(
        cls,
        cisds: Sequence[CISD],
        symbol: Symbol,
        timeframe: TimeFrame,
    ) -> None:
        """Batch-save CISDs; existing confirmation records remain unchanged."""
        from Assets.Models.cisd import CISD

        cls._validate_scope(symbol, timeframe)

        if not isinstance(cisds, Sequence) or isinstance(cisds, (str, bytes)):
            raise TypeError("cisds must be a sequence of CISD objects.")
        if any(not isinstance(cisd, CISD) for cisd in cisds):
            raise TypeError("cisds must contain only CISD objects.")

        # One confirmation timestamp can contain a separate CISD per direction.
        prepared: dict[tuple[str, str], str] = {}

        for cisd in cisds:
            if not cisd.is_valid:
                raise ValueError("Cannot save an invalid CISD.")

            confirmation_time = cisd.time
            if confirmation_time is None:
                raise ValueError(
                    "Cannot save a CISD without a confirmation time."
                )

            # Keep one candle per timestamp and store the candles chronologically.
            rallies_by_time = {
                candle.time.isoformat(): candle
                for candle in cisd.rallies
            }
            ordered_rallies = sorted(
                rallies_by_time.values(),
                key=lambda candle: candle.time,
            )

            rallies_json = json.dumps(
                [
                    {
                        "time": candle.time.isoformat(),
                        "open": float(candle.open),
                        "high": float(candle.high),
                        "low": float(candle.low),
                        "close": float(candle.close),
                    }
                    for candle in ordered_rallies
                ],
                separators=(",", ":"),
                allow_nan=False,
            )

            key = (confirmation_time.isoformat(), cisd.direction.value)
            prepared.setdefault(key, rallies_json)

        if not prepared:
            return

        cls.init_db()

        rows = [
            (
                symbol.value,
                timeframe.value,
                confirmation_time,
                direction,
                rallies_json,
            )
            for (confirmation_time, direction), rallies_json
            in prepared.items()
        ]

        with cls._connection() as connection:
            connection.executemany(
                """
                INSERT INTO cisds
                    (symbol, timeframe, time, direction, rallies_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(symbol, timeframe, time, direction) DO NOTHING
                """,
                rows,
            )

    @classmethod
    def _from_row(cls, row: sqlite3.Row) -> CISD:
        """Rebuild a CISD and its rally candles from a database row."""
        from Assets.Models.cisd import CISD

        try:
            rally_data = json.loads(row["rallies_json"])
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"CISD {row['id']} contains invalid rally JSON."
            ) from exc

        if not isinstance(rally_data, list):
            raise ValueError(
                f"CISD {row['id']} rally data must be a JSON list."
            )

        rallies: list[Candle] = []
        for item in rally_data:
            if not isinstance(item, dict):
                raise ValueError(
                    f"CISD {row['id']} contains an invalid rally candle."
                )

            try:
                rallies.append(
                    Candle(
                        time=datetime.fromisoformat(item["time"]),
                        open=float(item["open"]),
                        high=float(item["high"]),
                        low=float(item["low"]),
                        close=float(item["close"]),
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    f"CISD {row['id']} contains incomplete rally data."
                ) from exc

        return CISD(
            id=int(row["id"]),
            rallies=rallies,
            direction=Direction(row["direction"]),
            confirmation_time=datetime.fromisoformat(row["time"]),
            symbol=Symbol(row["symbol"]),
            timeframe=TimeFrame(row["timeframe"]),
        )

    @classmethod
    def _fetch(
        cls,
        *,
        where_sql: str,
        params: tuple[str | int, ...],
        order_sql: str,
        limit: int | None = None,
    ) -> list[CISD]:
        """Fetch CISDs and deserialize their rally candles."""
        cls.init_db()

        limit_sql = ""
        query_params = params
        if limit is not None:
            limit_sql = " LIMIT ?"
            query_params = (*params, limit)

        query = f"""
            SELECT
                c.id,
                c.symbol,
                c.timeframe,
                c.time,
                c.direction,
                c.rallies_json
            FROM cisds AS c
            WHERE {where_sql}
            ORDER BY {order_sql}
            {limit_sql}
        """

        with cls._connection() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(query, query_params).fetchall()

        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_all(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            start_time: datetime | None = None,
    ) -> list[CISD]:
        cls._validate_scope(symbol, timeframe)

        where_sql = "c.symbol = ? AND c.timeframe = ?"
        params: tuple = (symbol.value, timeframe.value)

        if start_time is not None:
            where_sql += " AND julianday(c.time) >= julianday(?)"
            params += (start_time.isoformat(),)

        return cls._fetch(
            where_sql=where_sql,
            params=params,
            order_sql="julianday(c.time) ASC, c.id ASC",
        )


    @classmethod
    def get_in_time_range(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
        start_time: datetime,
        end_time: datetime,
    ) -> list[CISD]:
        cls._validate_scope(symbol, timeframe)
        cls._validate_time_range(start_time, end_time)

        return cls._fetch(
            where_sql=(
                "c.symbol = ? AND c.timeframe = ? "
                "AND julianday(c.time) >= julianday(?) "
                "AND julianday(c.time) <= julianday(?)"
            ),
            params=(
                symbol.value,
                timeframe.value,
                start_time.isoformat(),
                end_time.isoformat(),
            ),
            order_sql="julianday(c.time) ASC, c.id ASC",
        )

    @classmethod
    def get_last(
        cls,
        symbol: Symbol,
        timeframe: TimeFrame,
        direction: Direction | None = None,
    ) -> CISD | None:
        cls._validate_scope(symbol, timeframe)

        conditions = ["c.symbol = ?", "c.timeframe = ?"]
        params: tuple[str | int, ...] = (symbol.value, timeframe.value)

        if direction is not None:
            if not isinstance(direction, Direction):
                raise TypeError("direction must be a Direction or None.")
            if direction.is_none:
                raise ValueError("Direction.NONE is not valid for get_last().")

            conditions.append("c.direction = ?")
            params += (direction.value,)

        cisds = cls._fetch(
            where_sql=" AND ".join(conditions),
            params=params,
            order_sql="julianday(c.time) DESC, c.id DESC",
            limit=1,
        )
        return cisds[0] if cisds else None

    @classmethod
    def get_by_id(cls, cisd_id: int) -> CISD | None:
        if isinstance(cisd_id, bool) or not isinstance(cisd_id, int):
            raise TypeError("cisd_id must be an integer.")
        if cisd_id <= 0:
            raise ValueError("cisd_id must be positive.")

        cisds = cls._fetch(
            where_sql="c.id = ?",
            params=(cisd_id,),
            order_sql="c.id ASC",
            limit=1,
        )
        return cisds[0] if cisds else None

    @classmethod
    def get_metadata_by_ids(
        cls,
        cisd_ids: Sequence[int],
    ) -> dict[int, tuple[Symbol, TimeFrame, datetime]]:
        """Fetch CISD metadata without loading or parsing rally JSON."""
        if not isinstance(cisd_ids, Sequence) or isinstance(
            cisd_ids,
            (str, bytes),
        ):
            raise TypeError(
                "cisd_ids must be a sequence of positive integers."
            )

        for cisd_id in cisd_ids:
            if isinstance(cisd_id, bool) or not isinstance(cisd_id, int):
                raise TypeError("cisd_ids must contain only integers.")
            if cisd_id <= 0:
                raise ValueError(
                    "cisd_ids must contain only positive integers."
                )

        normalized_ids = tuple(dict.fromkeys(cisd_ids))
        if not normalized_ids:
            return {}

        cls.init_db()
        metadata: dict[int, tuple[Symbol, TimeFrame, datetime]] = {}

        with cls._connection() as connection:
            for offset in range(0, len(normalized_ids), cls._CHUNK_SIZE):
                id_chunk = normalized_ids[offset:offset + cls._CHUNK_SIZE]
                placeholders = ", ".join("?" for _ in id_chunk)

                rows = connection.execute(
                    f"""
                    SELECT id, symbol, timeframe, time
                    FROM cisds
                    WHERE id IN ({placeholders})
                    """,
                    id_chunk,
                ).fetchall()

                metadata.update(
                    {
                        int(row[0]): (
                            Symbol(row[1]),
                            TimeFrame(row[2]),
                            datetime.fromisoformat(row[3]),
                        )
                        for row in rows
                    }
                )

        return metadata

    @staticmethod
    def _validate_scope(symbol: Symbol, timeframe: TimeFrame) -> None:
        if not isinstance(symbol, Symbol):
            raise TypeError("symbol must be a Symbol.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

    @staticmethod
    def _validate_time_range(
        start_time: datetime,
        end_time: datetime,
    ) -> None:
        if not isinstance(start_time, datetime):
            raise TypeError("start_time must be a datetime.")
        if not isinstance(end_time, datetime):
            raise TypeError("end_time must be a datetime.")

        start_is_aware = start_time.utcoffset() is not None
        end_is_aware = end_time.utcoffset() is not None
        if start_is_aware != end_is_aware:
            raise ValueError(
                "start_time and end_time must both be timezone-aware "
                "or both be timezone-naive."
            )

        if start_time > end_time:
            raise ValueError(
                "start_time must be earlier than or equal to end_time."
            )
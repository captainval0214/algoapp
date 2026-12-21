from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import contextmanager
from typing import Iterator

from Assets.Config.db_path import CANDLE_SHAPE_DB_PATH
from Assets.Enums.general import Direction
from Assets.Models.candle import Candle
from Assets.Models.geometry import Geometry


class CandleShape:
    def __init__(self) -> None:
        self._class_cache: dict[tuple[str, int, int, int], str] = {}
        self._create_tables()

    @staticmethod
    @contextmanager
    def _connection() -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(CANDLE_SHAPE_DB_PATH)
        connection.row_factory = sqlite3.Row

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @classmethod
    def _create_tables(cls) -> None:
        with cls._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS candle_shapes (
                    id TEXT PRIMARY KEY,
                    direction TEXT NOT NULL,
                    up INTEGER NOT NULL,
                    body INTEGER NOT NULL,
                    down INTEGER NOT NULL,
                    UNIQUE (direction, up, body, down)
                )
                """
            )

    @staticmethod
    def _geometry_key(geometry: Geometry) -> tuple[str, int, int, int]:
        return (
            geometry.direction.value,
            geometry.up,
            geometry.body,
            geometry.down,
        )

    def classify(self, candle: Candle) -> str:
        """Private strategy implementation omitted. classify performs proprietary market-event analysis."""
        pass

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Geometry:
        return Geometry(
            up=int(row["up"]),
            body=int(row["body"]),
            down=int(row["down"]),
            direction=Direction(row["direction"]),
        )

    def get_class(self, class_id: str) -> Geometry | None:
        """Return a Geometry by class ID, or None when it is not found."""
        if not isinstance(class_id, str):
            raise TypeError("class_id must be a string.")

        self._create_tables()

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id, direction, up, body, down
                FROM candle_shapes
                WHERE id = ?
                """,
                (class_id,),
            ).fetchone()

        return self._from_row(row) if row is not None else None

    @classmethod
    def get_all(cls) -> list[Geometry]:
        """Return all stored candle geometries."""
        cls._create_tables()

        with cls._connection() as connection:
            rows = connection.execute(
                """
                SELECT id, direction, up, body, down
                FROM candle_shapes
                ORDER BY id
                """
            ).fetchall()

        return [cls._from_row(row) for row in rows]

    def count(self) -> int:
        """Return the number of stored candle shapes."""
        self._create_tables()

        with self._connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM candle_shapes"
            ).fetchone()

        return int(row["total"])

    def scan(self, candles: Sequence[Candle]) -> list[str]:
        """Private strategy implementation omitted. scan performs proprietary market-event analysis."""
        pass

    def close(self) -> None:
        """Compatibility method; database connections are closed per operation."""

    def __enter__(self) -> CandleShape:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

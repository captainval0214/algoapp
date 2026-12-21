from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import TypedDict
from zoneinfo import ZoneInfo

from Assets.Config.db_path import (
    CANDLE_CACHE_DB_PATH,
    CANDLE_CLOSURE_DB_PATH,
    CANDLE_RELATIONSHIP_DB_PATH,
    CANDLE_SHAPE_DB_PATH,
    CISD_PATH,
    ENTRY_TRADES_DB_PATH,
    POI_DB_PATH,
    POI_MITIGATION_DB_PATH,
)
from Assets.Enums.timeframes import TimeFrame
from Assets.Logics.time_cache import TimeCache


_NEW_YORK = ZoneInfo("America/New_York")

_DATABASE_PATHS: tuple[tuple[str, Path], ...] = (
    ("Candle shapes", CANDLE_SHAPE_DB_PATH),
    ("Candle closures", CANDLE_CLOSURE_DB_PATH),
    ("Time cache", CANDLE_CACHE_DB_PATH),
    ("Entries and orders", ENTRY_TRADES_DB_PATH),
    ("CISDs", CISD_PATH),
    ("Candle relationships", CANDLE_RELATIONSHIP_DB_PATH),
    ("POIs", POI_DB_PATH),
    ("POI mitigations", POI_MITIGATION_DB_PATH),
)


class _ColumnSnapshot(TypedDict):
    name: str
    data_type: str
    not_null: bool
    default_value: str | None
    primary_key_position: int


class _TableSnapshot(TypedDict):
    name: str
    row_count: int
    column_count: int
    columns: list[_ColumnSnapshot]


class _DatabaseSnapshot(TypedDict):
    name: str
    table_count: int
    column_count: int
    record_count: int
    tables: list[_TableSnapshot]


def _quote_identifier(identifier: str) -> str:
    """Quote a SQLite identifier, escaping embedded quote characters."""
    return '"' + identifier.replace('"', '""') + '"'


def _get_time_cache_snapshot() -> tuple[list[dict[str, str]], int]:
    timeframe_order = {
        timeframe: index
        for index, timeframe in enumerate(TimeFrame)
    }
    records = sorted(
        TimeCache.get_all(),
        key=lambda record: (
            record.symbol.value,
            timeframe_order[record.timeframe],
        ),
    )

    time_cache = [
        {
            "symbol": record.symbol.value,
            "timeframe": record.timeframe.value,
            "last_time": record.last_time.isoformat(),
            "next_time": record.next_time.isoformat(),
        }
        for record in records
    ]

    symbol_count = len({record.symbol for record in records})
    return time_cache, symbol_count


def _get_database_snapshot(name: str, path: Path) -> _DatabaseSnapshot:
    tables: list[_TableSnapshot] = []
    column_count = 0
    record_count = 0

    if path.is_file():
        with closing(sqlite3.connect(path, timeout=5)) as connection:
            connection.row_factory = sqlite3.Row

            table_names = [
                row["name"]
                for row in connection.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                      AND name NOT GLOB 'sqlite_*'
                    ORDER BY name
                    """
                )
            ]

            for table_name in table_names:
                quoted_name = _quote_identifier(table_name)
                column_rows = connection.execute(
                    f"PRAGMA table_info({quoted_name})"
                ).fetchall()
                row = connection.execute(
                    f"SELECT COUNT(*) AS row_count FROM {quoted_name}"
                ).fetchone()
                table_row_count = int(row["row_count"]) if row else 0

                columns: list[_ColumnSnapshot] = [
                    {
                        "name": str(column["name"]),
                        "data_type": str(column["type"] or ""),
                        "not_null": bool(column["notnull"]),
                        "default_value": (
                            None
                            if column["dflt_value"] is None
                            else str(column["dflt_value"])
                        ),
                        "primary_key_position": int(column["pk"]),
                    }
                    for column in column_rows
                ]

                tables.append(
                    {
                        "name": table_name,
                        "row_count": table_row_count,
                        "column_count": len(columns),
                        "columns": columns,
                    }
                )
                column_count += len(columns)
                record_count += table_row_count

    return {
        "name": name,
        "table_count": len(tables),
        "column_count": column_count,
        "record_count": record_count,
        "tables": tables,
    }


def get_dashboard_snapshot() -> dict[str, object]:
    """Return dashboard cache and database statistics with schema details."""
    time_cache, symbol_count = _get_time_cache_snapshot()
    databases = [
        _get_database_snapshot(name, path)
        for name, path in _DATABASE_PATHS
    ]

    return {
        "generated_at": datetime.now(_NEW_YORK).isoformat(),
        "summary": {
            "symbol_count": symbol_count,
            "cache_stream_count": len(time_cache),
            "database_count": len(_DATABASE_PATHS),
            "record_count": sum(
                database["record_count"]
                for database in databases
            ),
        },
        "time_cache": time_cache,
        "databases": databases,
    }

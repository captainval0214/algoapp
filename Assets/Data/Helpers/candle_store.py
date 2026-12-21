from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from Assets.Config.db_path import DB_ROOT
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle

CANDLE_HISTORY_DB_PATH = DB_ROOT / "MarketData" / "candles.db"


@dataclass(frozen=True, slots=True)
class CandleStore:
    """SQLite-backed store for candles keyed by symbol, timeframe, and time."""

    db_path: Path = CANDLE_HISTORY_DB_PATH

    def __post_init__(self) -> None:
        if not isinstance(self.db_path, Path):
            raise TypeError("db_path must be a pathlib.Path.")
        object.__setattr__(self, "db_path", self.db_path.expanduser().resolve())

    @staticmethod
    def _validate_scope(symbol: Symbol, timeframe: TimeFrame) -> None:
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

    @staticmethod
    def _validate_datetime(value: datetime | None, name: str) -> None:
        if value is not None and (
            not isinstance(value, datetime)
            or value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise ValueError(f"{name} must be a timezone-aware datetime.")

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS candles (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                time TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                spread INTEGER,
                PRIMARY KEY (symbol, timeframe, time)
            ) WITHOUT ROWID
            """
        )
        return connection

    @staticmethod
    def _to_candle(row: sqlite3.Row) -> Candle:
        return Candle(
            datetime.fromisoformat(row["time"]),
            row["open"],
            row["high"],
            row["low"],
            row["close"],
            row["spread"],
        )

    def save_candles(
        self,
        symbol: Symbol,
        timeframe: TimeFrame,
        candles: Iterable[Candle],
    ) -> int:
        """Insert or update OHLC history for one symbol and timeframe."""
        self._validate_scope(symbol, timeframe)
        rows: list[tuple[str, str, str, float, float, float, float, int | None]] = []
        for candle in candles:
            if not isinstance(candle, Candle):
                raise TypeError("candles must contain Candle objects.")
            self._validate_datetime(candle.time, "candle.time")
            rows.append(
                (
                    symbol.value,
                    timeframe.value,
                    candle.time.isoformat(),
                    candle.open,
                    candle.high,
                    candle.low,
                    candle.close,
                    candle._spread,
                )
            )

        if not rows:
            return 0

        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO candles(symbol, timeframe, time, open, high, low, close, spread)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, timeframe, time) DO UPDATE SET
                    open=excluded.open,
                    high=excluded.high,
                    low=excluded.low,
                    close=excluded.close,
                    spread=excluded.spread
                """,
                rows,
            )
        return len(rows)

    def load_candles(
        self,
        symbol: Symbol,
        timeframe: TimeFrame,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[Candle]:
        """Read saved candles in timestamp order, optionally bounded by aware times."""
        self._validate_scope(symbol, timeframe)
        self._validate_datetime(start, "start")
        self._validate_datetime(end, "end")
        if start is not None and end is not None and start > end:
            raise ValueError("start must not be later than end.")

        clauses = ["symbol=?", "timeframe=?"]
        params: list[object] = [symbol.value, timeframe.value]
        if start is not None:
            clauses.append("time>=?")
            params.append(start.isoformat())
        if end is not None:
            clauses.append("time<=?")
            params.append(end.isoformat())

        with self._connect() as connection:
            records = connection.execute(
                "SELECT time, open, high, low, close, spread FROM candles WHERE "
                + " AND ".join(clauses)
                + " ORDER BY time",
                params,
            ).fetchall()

        return [self._to_candle(row) for row in records]

    def get_candle(
        self,
        symbol: Symbol,
        timeframe: TimeFrame,
        candle_time: datetime,
    ) -> Candle | None:
        """Return one exact saved candle, or None if the timestamp is absent."""
        self._validate_scope(symbol, timeframe)
        self._validate_datetime(candle_time, "candle_time")
        if candle_time is None:
            raise ValueError("candle_time must be a timezone-aware datetime.")

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT time, open, high, low, close, spread
                FROM candles
                WHERE symbol=? AND timeframe=? AND time=?
                """,
                (symbol.value, timeframe.value, candle_time.isoformat()),
            ).fetchone()

        return None if row is None else self._to_candle(row)

    def coverage(self) -> list[dict[str, object]]:
        """Summarize local coverage per symbol and timeframe."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    symbol,
                    timeframe,
                    COUNT(*) AS candles,
                    MIN(time) AS first_time,
                    MAX(time) AS last_time
                FROM candles
                GROUP BY symbol, timeframe
                ORDER BY symbol, timeframe
                """
            ).fetchall()
        return [dict(row) for row in rows]


_DEFAULT_STORE = CandleStore()


def save_candles(symbol: Symbol, timeframe: TimeFrame, candles: Iterable[Candle]) -> int:
    """Compatibility wrapper around the default CandleStore."""
    return _DEFAULT_STORE.save_candles(symbol, timeframe, candles)


def load_candles(
    symbol: Symbol,
    timeframe: TimeFrame,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[Candle]:
    """Compatibility wrapper around the default CandleStore."""
    return _DEFAULT_STORE.load_candles(symbol, timeframe, start=start, end=end)


def get_candle(
    symbol: Symbol,
    timeframe: TimeFrame,
    candle_time: datetime,
) -> Candle | None:
    """Compatibility wrapper around the default CandleStore."""
    return _DEFAULT_STORE.get_candle(symbol, timeframe, candle_time)


def coverage() -> list[dict[str, object]]:
    """Compatibility wrapper around the default CandleStore."""
    return _DEFAULT_STORE.coverage()

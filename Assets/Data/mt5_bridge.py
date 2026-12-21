from datetime import  timezone

try:
    import MetaTrader5 as Mt5
except ImportError:  # MT5 is optional for local-data and hosted deployments.
    Mt5 = None

import pandas as pd
import pytz

from Assets.Models.candle import Candle
from Assets.Config.var import TIMEFRAME_MAP, START_DATE

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
USE_LOCAL = True

BROKER_TO_NY_OFFSET_HOURS = 7

NY_TZ = pytz.timezone("America/New_York")
UTC_TZ = pytz.timezone("Etc/UTC")


# ---------------------------------------------------------------------------
# Time utilities
# ---------------------------------------------------------------------------
from datetime import date, datetime, timedelta

NY_SESSION_ROLLOVER_HOUR = 17


def daily_session_date(candle_time: datetime) -> date:
    ny_time = candle_time.astimezone(NY_TZ)

    if ny_time.hour >= NY_SESSION_ROLLOVER_HOUR:
        return ny_time.date() + timedelta(days=1)

    return ny_time.date()

def to_utc(dt: datetime) -> datetime:
    """
    Convert a datetime to UTC.

    Naive datetime are interpreted as UTC.
    Timezone-aware datetime are converted to UTC.
    """

    if dt.tzinfo is None:
        return UTC_TZ.localize(dt)

    return dt.astimezone(UTC_TZ)


def broker_time_to_new_york(
        timestamps: pd.Series,
) -> pd.Series:
    """
    Convert MT5 broker timestamps to timezone-aware New York time.

    The current IC Markets configuration is assumed to maintain a
    7-hour difference between broker server time and New York wall time.

    The resulting timestamps are localized using America's real DST rules.
    """

    broker_time = pd.to_datetime(
        timestamps,
        unit="s",
    )

    ny_wall_time = (
            broker_time
            - timedelta(hours=BROKER_TO_NY_OFFSET_HOURS)
    )

    return ny_wall_time.dt.tz_localize(
        NY_TZ,
        ambiguous="NaT",
        nonexistent="shift_forward",
    )


# ---------------------------------------------------------------------------
# MT5 connection
# ---------------------------------------------------------------------------

class MT5Connection:
    """Responsible only for the MT5 terminal connection."""

    def __init__(self):
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    def connect(self) -> "MT5Connection":
        """Initialize the MT5 terminal."""

        if self._connected:
            return self

        if Mt5 is None:
            raise RuntimeError("MetaTrader5 is unavailable. Enable local data or install the MT5 terminal package.")
        if not Mt5.initialize():
            raise RuntimeError(
                f"MT5 initialize() failed: {Mt5.last_error()}"
            )

        self._connected = True

        return self

    def disconnect(self) -> None:
        """Shutdown the MT5 terminal connection."""
        if not self._connected:
            return

        Mt5.shutdown()
        self._connected = False

    def require_connection(self) -> None:
        """Ensure MT5 is connected before performing an operation."""

        if not self._connected:
            raise RuntimeError(
                "MT5 is not connected. "
                "Call connect() or use 'with MT5Connection()'."
            )

    def __enter__(self) -> "MT5Connection":
        return self.connect()

    def __exit__(
            self,
            exc_type,
            exc_value,
            traceback,
    ) -> None:
        self.disconnect()


# ---------------------------------------------------------------------------
# Historical Data
# ---------------------------------------------------------------------------

class MT5Data:
    """
    Responsible for retrieving and transforming historical MT5 Data.

    Expects an already-connected MT5 terminal.
    """

    def __init__(self, connection: MT5Connection):
        self.connection = connection

    def copy_rates(
            self,
            *,
            symbol: str,
            timeframe: str,
            date_from: datetime,
            date_to: datetime,
            drop_last: bool,
    ) -> pd.DataFrame:
        """
        Fetch historical OHLC Data.

        The returned DataFrame has a timezone-aware
        America/New_York DatetimeIndex.

        Args:
            symbol:
                MT5 symbol, e.g. "EURUSD".

            timeframe:
                One of M1, M3, M5, M30, H1, H4, D1.

            date_from:
                Start of requested range.

            date_to:
                End of requested range.

        Returns:
            DataFrame indexed by New York time with:

                open
                high
                low
                close
                volume
                :param symbol:
                :param timeframe:
                :param date_from:
                :param date_to:
                :param drop_last:
        """

        self.connection.require_connection()

        timeframe = timeframe.upper()

        self._validate_timeframe(timeframe)

        utc_from = to_utc(date_from)
        utc_to = to_utc(date_to)
        self._validate_dates(utc_from, utc_to)

        self._select_symbol(symbol)

        rates = Mt5.copy_rates_range(
            symbol,
            TIMEFRAME_MAP[timeframe],
            utc_from,
            utc_to,
        )

        if rates is None:
            raise RuntimeError(
                f"MT5 request failed for {symbol} {timeframe}: "
                f"{Mt5.last_error()}"
            )

        if len(rates) == 0:
            raise RuntimeError(
                f"No Data returned for {symbol} {timeframe}."
            )

        rates_df = self._build_dataframe(rates,timeframe)
        if drop_last:
            return rates_df.iloc[:-1].copy()
        return rates_df.copy()

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_timeframe(timeframe: str) -> None:
        if timeframe not in TIMEFRAME_MAP:
            available = ", ".join(TIMEFRAME_MAP)

            raise ValueError(
                f"Unsupported timeframe '{timeframe}'. "
                f"Available timeframes: {available}"
            )

    @staticmethod
    def _validate_dates(
            date_from: datetime,
            date_to: datetime,
    ) -> None:
        if date_from >= date_to:
            raise ValueError(
                "date_from must be earlier than date_to."
            )

    @staticmethod
    def _select_symbol(symbol: str) -> None:
        if not Mt5.symbol_select(symbol, True):
            raise RuntimeError(
                f"Could not select symbol '{symbol}': "
                f"{Mt5.last_error()}"
            )

    # ------------------------------------------------------------------
    # Data transformation
    # ------------------------------------------------------------------

    @staticmethod
    def _build_dataframe(rates,tf:str) -> pd.DataFrame:
        """Convert raw MT5 rates into the project's Data format."""

        df = pd.DataFrame(rates)

        df.rename(
            columns={
                "tick_volume": "volume",
            },
            inplace=True,
        )

        df["time"] = broker_time_to_new_york(
            df["time"]
        )
        htf_s = {
            *(f"D{i}" for i in range(1, 11)),
            *(f"W{i}" for i in range(1, 11)),
            *(f"MN{i}" for i in range(1, 11)),
        }

        # After converting broker timestamps to New York time:
        if tf in htf_s:
            df["time"] = (
                    df["time"].dt.normalize()
                    + pd.Timedelta(days=1)
            )

        return (
            df[
                [
                    "time",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    'spread'
                ]
            ]
            .set_index("time")
            .sort_index()
        )

    def copy_last_closed_candle(
            self,
            symbol: str,
            timeframe: str,
    ) -> pd.DataFrame:
        """Fetch the latest completed candle as a one-row DataFrame."""
        self.connection.require_connection()

        timeframe = timeframe.upper()
        self._validate_timeframe(timeframe)
        self._select_symbol(symbol)

        rates = Mt5.copy_rates_from_pos(
            symbol,
            TIMEFRAME_MAP[timeframe],
            1,  # Position 0 is the forming candle.
            1,
        )

        if rates is None:
            raise RuntimeError(
                f"MT5 request failed for {symbol} {timeframe}: "
                f"{Mt5.last_error()}"
            )
        if len(rates) == 0:
            raise RuntimeError(
                f"No closed candle returned for {symbol} {timeframe}."
            )

        return self._build_dataframe(rates,timeframe)


# ---------------------------------------------------------------------------
# High-level bridge
# ---------------------------------------------------------------------------

class MT5Bridge:
    """
    High-level interface for the MT5 connection and Data layer.

    Example:

        with MT5Bridge() as bridge:
            df = bridge.copy_rates(
                "EURUSD",
                "M5",
                date_from,
                date_to
            )
    """

    def __init__(self):
        self.connection = MT5Connection()
        self.data = MT5Data(self.connection)

    def connect(self) -> "MT5Bridge":
        """Connect to MT5."""

        self.connection.connect()

        return self

    def disconnect(self) -> None:
        """Disconnect from MT5."""

        self.connection.disconnect()

    def copy_rates(
            self,
            *,
            symbol: str,
            timeframe: str,
            date_from: datetime,
            date_to: datetime,
            drop_last: bool,
    ) -> pd.DataFrame:
        """Fetch historical OHLC Data."""

        return self.data.copy_rates(
            symbol=symbol,
            timeframe=timeframe,
            date_from=date_from,
            date_to=date_to,
            drop_last=drop_last,
        )

    def copy_last_closed_candle(
            self,
            symbol: str,
            timeframe: str,
    ) -> pd.DataFrame:
        return self.data.copy_last_closed_candle(symbol, timeframe)

    def account_info(self):
        """Return MT5 account information."""

        self.connection.require_connection()

        return Mt5.account_info()

    def terminal_info(self):
        """Return MT5 terminal information."""

        self.connection.require_connection()

        return Mt5.terminal_info()

    def verify_ny_offset(
            self,
            symbol: str = "EURUSD",
    ) -> None:
        """
        Display the latest MT5 tick and current UTC time.

        This is a diagnostic helper for checking the broker-to-New-York
        timestamp assumption.
        """

        self.connection.require_connection()

        tick = Mt5.symbol_info_tick(symbol)

        if tick is None:
            print(f"No tick Data available for {symbol}")
            return

        server_time = datetime.fromtimestamp(
            tick.time2,
            tz=timezone.utc,
        )

        now_utc = datetime.now(timezone.utc)

        print(
            f"Latest {symbol} tick: "
            f"{server_time}"
        )

        print(
            f"Current UTC time: "
            f"{now_utc}"
        )

        print(
            "Compare these values with a known New York clock "
            "to verify the broker offset."
        )

    def __enter__(self) -> "MT5Bridge":
        return self.connect()

    def __exit__(
            self,
            exc_type,
            exc_value,
            traceback,
    ) -> None:
        self.disconnect()

    @staticmethod
    def get_candle_at(
            candle_time: datetime,
            symbol: str,
            timeframe: str,
    ) -> Candle | None:
        if not isinstance(candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")
        if candle_time.tzinfo is None or candle_time.utcoffset() is None:
            raise ValueError("candle_time must be timezone-aware.")

        target_utc = to_utc(candle_time)

        candles = load_candles(
            symbol=symbol,
            timeframe=timeframe,
            date_from=target_utc - timedelta(days=1),
            date_to=target_utc + timedelta(days=1),
            drop_last=False,
        )

        return next(
            (candle for candle in candles if candle.time == candle_time),
            None,
        )

    @staticmethod
    def get_candle_and_previous_at(
            candle_time: datetime,
            symbol: str,
            timeframe: str,
    ) -> tuple[Candle | None, Candle | None]:
        if not isinstance(candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")
        if candle_time.tzinfo is None or candle_time.utcoffset() is None:
            raise ValueError("candle_time must be timezone-aware.")

        target_utc = to_utc(candle_time)

        # Allow enough history to find the prior bar across weekends,
        # including for daily and weekly charts.
        lookback_days = {
            "D1": 10,
            "W1": 15,
        }.get(timeframe, 4)

        candles = load_candles(
            symbol=symbol,
            timeframe=timeframe,
            date_from=target_utc - timedelta(days=lookback_days),
            date_to=target_utc + timedelta(days=1),
            drop_last=False,
        )
        candles.sort(key=lambda candle: candle.time)

        index = next(
            (i for i, candle in enumerate(candles) if candle.time == candle_time),
            None,
        )
        if index is None:
            return None, None

        previous = candles[index - 1] if index > 0 else None
        return candles[index], previous


# ---------------------------------------------------------------------------
# Convenience function
# ---------------------------------------------------------------------------

def load_rates(
        *,
        symbol: str,
        timeframe: str,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        drop_last: bool = True,
) -> pd.DataFrame:
    """Load market rates and manage the MT5 connection automatically."""
    if date_from is None:
        date_from = START_DATE
    else:
        date_from = to_utc(date_from)

    if date_to is None:
        date_to = datetime.now(timezone.utc) + timedelta(days=2)
    else:
        date_to = to_utc(date_to)

    date_from -= timedelta(days=1)

    if USE_LOCAL:
        from Assets.Data.Helpers.candle_store import load_candles as load_saved_candles
        from Assets.Enums.symbol import Symbol
        from Assets.Enums.timeframes import TimeFrame

        try:
            selected_symbol = Symbol(symbol)
            selected_timeframe = TimeFrame(timeframe)
        except ValueError as exc:
            raise ValueError(f"Unsupported local market scope: {symbol} {timeframe}") from exc
        candles = load_saved_candles(
            selected_symbol,
            selected_timeframe,
            start=date_from.astimezone(NY_TZ),
            end=date_to.astimezone(NY_TZ),
        )
        index = pd.DatetimeIndex([c.time for c in candles], name="time")
        return pd.DataFrame(
            {
                "open": [c.open for c in candles],
                "high": [c.high for c in candles],
                "low": [c.low for c in candles],
                "close": [c.close for c in candles],
                "tick_volume": [0] * len(candles),
                "spread": [c._spread or 0 for c in candles],
                "real_volume": [0] * len(candles),
            },
            index=index,
        )

    with MT5Bridge() as bridge:
        return bridge.copy_rates(
            symbol=symbol,
            timeframe=timeframe,
            date_from=date_from,
            date_to=date_to,
            drop_last=drop_last,
        )


def load_candles(
        symbol: str,
        timeframe: str,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        drop_last: bool = True,
) -> list[Candle]:
    """Load market rates and convert them to Candle objects."""
    rates = load_rates(
        symbol=symbol,
        timeframe=timeframe,
        date_from=date_from,
        date_to=date_to,
        drop_last=drop_last,
    )

    return sorted(
        Candle.from_dataframes(rates),
        key=lambda candle: candle.time,
    )
def load_candles_dict(
    symbol: str,
    timeframe: str,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    drop_last: bool = True,
) -> dict[datetime, Candle]:
    """Load market rates and return candles indexed by timestamp."""
    rates = load_rates(
        symbol=symbol,
        timeframe=timeframe,
        date_from=date_from,
        date_to=date_to,
        drop_last=drop_last,
    )

    candles = Candle.from_dataframes(rates)

    return {
        candle.time: candle
        for candle in sorted(candles, key=lambda candle: candle.time)
    }


def load_candle_timestamps(
    symbol: str,
    timeframe: str,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list[datetime]:
    """Load candle timestamps in ascending order."""
    rates = load_rates(
        symbol=symbol,
        timeframe=timeframe,
        date_from=date_from,
        date_to=date_to,
        drop_last=False,
    )

    return sorted(rates.index.to_pydatetime().tolist())


def load_last_closed_time(
        symbol: str,
        timeframe: str,
) -> datetime:
    """Load the latest completed candle and manage the MT5 connection."""

    if USE_LOCAL:
        from Assets.Data.Helpers.candle_store import load_candles as load_saved_candles
        from Assets.Enums.symbol import Symbol
        from Assets.Enums.timeframes import TimeFrame

        candles = load_saved_candles(Symbol(symbol), TimeFrame(timeframe))
        if not candles:
            raise RuntimeError(f"No local candles available for {symbol} {timeframe}.")
        return candles[-1].time

    with MT5Bridge() as bridge:
        return bridge.copy_last_closed_candle(symbol, timeframe).index[-1]


def get_candle_at(
        candle_time: datetime,
        symbol: str,
        timeframe: str,
) -> Candle | None:
    return MT5Bridge.get_candle_at(
        symbol=symbol,
        timeframe=timeframe,
        candle_time=candle_time,
    )


def get_candle_and_previous_at(
        candle_time: datetime,
        symbol: str,
        timeframe: str,
) -> tuple[Candle | None, Candle | None]:
    return MT5Bridge.get_candle_and_previous_at(
        symbol=symbol,
        timeframe=timeframe,
        candle_time=candle_time,
    )

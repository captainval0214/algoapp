# app.py
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from Assets.Config.var import START_DATE
from Assets.Data.Helpers.candle_store import load_candles as load_saved_candles, CandleStore
from Assets.Data.mt5_bridge import load_candles
from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle_relationship import CandleRelationshipRecord
from Assets.Models.poi_mitigation import POIMitigation


from Assets.Logics.logics import *

from Assets.snapshots import get_dashboard_snapshot as _get_dashboard_snapshot


@dataclass(frozen=True, slots=True)
class AppPublic:
    symbols: tuple[Symbol, ...]
    timeframes: tuple[TimeFrame, ...]
    start_date: datetime = START_DATE
    logics: Logics = field(default_factory=Logics, repr=False, compare=False)

    @staticmethod
    def get_candle_by_time(symbol: Symbol, timeframe: TimeFrame,time:datetime) -> Candle|None:
        return CandleStore().get_candle(symbol, timeframe, time)
    def __post_init__(self) -> None:
        if not isinstance(self.symbols, tuple):
            raise TypeError("symbols must be a tuple.")
        if any(not isinstance(symbol, Symbol) for symbol in self.symbols):
            raise TypeError("symbols must contain Symbol values.")

        symbols = tuple(dict.fromkeys(self.symbols))
        if not symbols:
            raise ValueError("At least one symbol is required.")
        object.__setattr__(self, "symbols", symbols)

        if not isinstance(self.timeframes, tuple):
            raise TypeError("timeframes must be a tuple.")
        if any(not isinstance(tf, TimeFrame) for tf in self.timeframes):
            raise TypeError("timeframes must contain TimeFrame values.")

        timeframes = tuple(dict.fromkeys(self.timeframes))
        if not timeframes:
            raise ValueError("At least one timeframe is required.")
        object.__setattr__(self, "timeframes", timeframes)

        if not isinstance(self.start_date, datetime):
            raise TypeError("start_date must be a datetime.")

        if not isinstance(self.logics, Logics):
            raise TypeError("modules must be a Logics instance.")

    def _resolve_scan_scope(
            self,
            symbols: tuple[Symbol, ...] | None = None,
            timeframes: tuple[TimeFrame, ...] | None = None,
    ) -> tuple[tuple[Symbol, ...], tuple[TimeFrame, ...]]:
        selected_symbols = self.symbols if symbols is None else tuple(
            dict.fromkeys(symbols)
        )
        selected_timeframes = self.timeframes if timeframes is None else tuple(
            dict.fromkeys(timeframes)
        )

        if not selected_symbols:
            raise ValueError("At least one symbol is required.")
        if any(not isinstance(symbol, Symbol) for symbol in selected_symbols):
            raise TypeError("symbols must contain Symbol values.")

        if not selected_timeframes:
            raise ValueError("At least one timeframe is required.")
        if any(not isinstance(tf, TimeFrame) for tf in selected_timeframes):
            raise TypeError("timeframes must contain TimeFrame values.")

        return selected_symbols, selected_timeframes

    def _load_candles(
            self,
            symbol: Symbol,
            timeframe: TimeFrame,
    ) -> list[Candle]:
        """Load candles for one symbol and timeframe."""
        start = self.start_date
        if start.tzinfo is None or start.utcoffset() is None:
            start = start.replace(tzinfo=ZoneInfo("America/New_York"))
        else:
            start = start.astimezone(ZoneInfo("America/New_York"))
        return load_saved_candles(symbol, timeframe, start=start)

    @staticmethod
    def _is_at_or_after(value: datetime, lower_bound: datetime) -> bool:
        """Compare candle times in their displayed wall time if one is naive."""
        value_is_aware = value.tzinfo is not None and value.utcoffset() is not None
        bound_is_aware = (
                lower_bound.tzinfo is not None
                and lower_bound.utcoffset() is not None
        )
        if value_is_aware != bound_is_aware:
            value = value.replace(tzinfo=None)
            lower_bound = lower_bound.replace(tzinfo=None)
        try:
            return value >= lower_bound
        except TypeError as exc:
            raise ValueError("Candle timestamps must be comparable.") from exc

    @classmethod
    def _load_candles_from(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            date_from: datetime,
    ) -> list[Candle]:
        """Load from a lower bound and discard the bridge's lookback candles."""
        candles = load_candles(
            symbol=symbol.value,
            timeframe=timeframe.value,
            date_from=date_from,
        )
        return [
            candle for candle in candles
            if cls._is_at_or_after(candle.time, date_from)
        ]

    @staticmethod
    def _normalize_poi_types(
            poi_types: tuple[POIType, ...] | None,
    ) -> tuple[POIType, ...]:
        if poi_types is None:
            selected = tuple(POIType)
        else:
            if not isinstance(poi_types, tuple):
                raise TypeError("poi_types must be a tuple of POIType values or None.")
            if any(not isinstance(poi_type, POIType) for poi_type in poi_types):
                raise TypeError("poi_types must contain POIType values.")

            selected = tuple(dict.fromkeys(poi_types)) or tuple(POIType)

        # A combined swing scan already includes both swing directions.
        if POIType.SWING in selected:
            selected = tuple(
                poi_type
                for poi_type in selected
                if poi_type not in (POIType.SWING_HIGH, POIType.SWING_LOW)
            )

        return selected














    def get_poi_mitigation_events(
            self,
            *,
            symbol: Symbol,
            start_time: datetime,
            end_time: datetime,
            poi_timeframe: TimeFrame | None = None,
            poi_type: POIType | None = None,
            limit: int = 100,
            offset: int = 0,
    ) -> tuple[tuple[tuple[POIMitigation, POI | None, Candle | None], ...], int]:
        """Return mitigation events with linked POIs and matching source bars."""
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")

        events, total = self.logics.poi_mitigation_scanner.get_events(
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            timeframe=poi_timeframe,
            poi_type=poi_type,
            limit=limit,
            offset=offset,
        )

        pois_by_id: dict[int, POI | None] = {}
        for event in events:
            try:
                pois_by_id[event.poi_id] = self.logics.poi.get_by_id(event.poi_id)
            except LookupError:
                pois_by_id[event.poi_id] = None

        candles_by_timeframe: dict[TimeFrame, list[Candle]] = {}
        for source_timeframe in dict.fromkeys(
                event.poi_tf for event in events
        ):
            timeframe_events = [
                event for event in events
                if event.poi_tf is source_timeframe
            ]
            sample_time = timeframe_events[0].candle_time
            _, last_m1_time = source_timeframe.get_m1_time_range(sample_time)
            bar_duration = last_m1_time - sample_time + timedelta(minutes=1)
            range_start = (
                    min(event.candle_time for event in timeframe_events)
                    - bar_duration
            )
            range_end = (
                    max(event.candle_time for event in timeframe_events)
                    + bar_duration
            )

            try:
                candles_by_timeframe[source_timeframe] = load_candles(
                    symbol=symbol.value,
                    timeframe=source_timeframe.value,
                    date_from=range_start,
                    date_to=range_end,
                )
            except RuntimeError:
                # Keep event review available if MT5 has no source bar for this
                # historical interval or the terminal is temporarily offline.
                candles_by_timeframe[source_timeframe] = []

        enriched: list[tuple[POIMitigation, POI | None, Candle | None]] = []

        for event in events:
            _, last_m1_time = event.poi_tf.get_m1_time_range(event.candle_time)
            bar_duration = last_m1_time - event.candle_time + timedelta(minutes=1)

            source_candle: Candle | None = None
            for candidate in candles_by_timeframe.get(event.poi_tf, []):
                if (
                        candidate.time <= event.candle_time
                        < candidate.time + bar_duration
                        and (
                        source_candle is None
                        or candidate.time > source_candle.time
                )
                ):
                    source_candle = candidate

            enriched.append((event, pois_by_id[event.poi_id], source_candle))

        return tuple(enriched), total


    @classmethod
    def get_dashboard_snapshot(cls):
        return _get_dashboard_snapshot()

    @classmethod
    def get_candle_interaction_frequencies(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
    ) -> tuple[tuple[tuple[str, int], ...], int]:
        """Read interaction counts through the application facade."""
        return Logics.candle_closure.get_interaction_frequencies(
            symbol=symbol,
            timeframe=timeframe,
        )

    @classmethod
    def get_candle_interaction_group_frequencies(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
    ) -> tuple[tuple[tuple[str, int], ...], int]:
        """Read interaction counts through the application facade."""
        return Logics.candle_closure.get_interaction_group_frequencies(
            symbol=symbol,
            timeframe=timeframe,
        )

    @classmethod
    def get_candle_relationship_records(
            cls,
            *,
            symbols: tuple[Symbol, Symbol],
            timeframe: TimeFrame,
            limit: int = 200,
    ) -> tuple[tuple[CandleRelationshipRecord, ...], int]:

        return Logics.candle_relationship.get_recent_event(
            symbols=symbols,
            timeframe=timeframe,
            limit=limit,

        )

    @classmethod
    def get_candle_shape_cluster_centers(cls) -> tuple[tuple[float, ...], ...]:
        """Read saved KMeans centers for display; model training stays private."""
        clusterer = Logics.candle_clusterer()
        centers = clusterer.get_centers().loc[:, ["up", "body", "down"]]
        return tuple(tuple(float(value) for value in row) for row in centers.to_numpy())

    @classmethod
    def get_candle_shape_cluster_view(cls) -> dict[str, object]:
        """Expose the saved model's centers without running training logic."""
        clusterer = Logics.candle_clusterer()
        center_frame = clusterer.get_centers().loc[:, ["up", "body", "down"]]
        centers = tuple(
            tuple(float(value) for value in row)
            for row in center_frame.to_numpy()
        )
        return {
            "available": bool(centers),
            "model": "Saved KMeans model",
            "cluster_count": clusterer.n_clusters,
            "centers": [list(center) for center in centers],
        }

    def load_candles(
            self,
            symbol: Symbol,
            timeframe: TimeFrame,
    ) -> list[Candle]:
        """Load candles through the public App facade."""
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")

        return self._load_candles(symbol, timeframe)

    def analyze_stored_candle(
            self,
            *,
            symbols: tuple[Symbol, ...],
            timeframe: TimeFrame,
            candle_time: datetime,
    ) -> dict[str, object]:
        from Assets.Logics.analytics import Analytics

        return Analytics(logics=self.logics).analyze_candle(
            symbols=symbols,
            timeframe=timeframe,
            candle_time=candle_time
        )
    @staticmethod
    def get_latest_candle_time(
            *,
            symbol: str,
            timeframe: str,
    ) -> datetime:
        selected_symbol = Symbol(symbol)
        selected_timeframe = TimeFrame(timeframe)
        latest_closure = Logics.candle_closure.get_last(
            selected_symbol,
            selected_timeframe,
        )
        if latest_closure is None:
            raise LookupError(
                f"No analyzed candles are saved for {symbol} {timeframe}."
            )
        candle = CandleStore().get_candle(
            selected_symbol,
            selected_timeframe,
            latest_closure.time,
        )
        if candle is None:
            raise LookupError(
                f"The latest {symbol} {timeframe} analysis record has no matching candle."
            )
        return latest_closure.time

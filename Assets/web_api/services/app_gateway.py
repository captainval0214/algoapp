# Assets/web_api/services/app_gateway.py

from __future__ import annotations
import threading
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, TypeVar
from zoneinfo import ZoneInfo

from Assets.Data.Helpers.cisd import CisdDB
from Assets.Data.Helpers.poi import POIDB
from app_public import AppPublic as App
from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.web_api.schemas import ScopeRequest

if TYPE_CHECKING:
    from Assets.Models.poi import POIModel

_APP_LOCK = threading.RLock()
_Result = TypeVar("_Result")


def get_record_text(record: dict[str, object], key: str) -> str:
    value = record.get(key)
    return value if isinstance(value, str) else ""


def get_record_number(record: dict[str, object], key: str) -> float | None:
    value = record.get(key)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None

    return float(value)


def parse_symbol(value: str) -> Symbol:
    try:
        symbol = Symbol(value.upper())
    except ValueError as exc:
        raise ValueError(f"Unsupported symbol: {value}") from exc

    if symbol is Symbol.NONE:
        raise ValueError("NONE is not a tradable symbol.")

    return symbol


def parse_timeframe(value: str) -> TimeFrame:
    try:
        return TimeFrame(value.upper())
    except ValueError as exc:
        raise ValueError(f"Unsupported timeframe: {value}") from exc


def parse_poi_type(value: str) -> POIType:
    try:
        return POIType(value.upper())
    except ValueError as exc:
        raise ValueError(f"Unsupported POI type: {value}") from exc


def parse_poi_types(
        values: list[str] | str | None,
) -> tuple[POIType, ...] | POIType | None:
    if values is None:
        return None
    if isinstance(values, str):
        return parse_poi_type(values)
    return tuple(parse_poi_type(value) for value in values)


def _with_killzone_siblings(
        poi_types: Sequence[POIType] | None,
) -> tuple[POIType, ...] | None:
    """Include opposite boundaries for selected killzones in drawn ranges."""
    if poi_types is None:
        return None

    expanded = list(dict.fromkeys(poi_types))
    for poi_type in poi_types:
        if not poi_type.is_killzone:
            continue

        side = "LOW" if poi_type.is_bsl else "HIGH"
        sibling_name = f"{poi_type.name.rsplit('_', 1)[0]}_{side}"
        sibling = POIType.__members__[sibling_name]
        if sibling not in expanded:
            expanded.append(sibling)

    return tuple(expanded)


def _serialize_killzone_ranges(pois: Sequence[POIModel]) -> list[dict[str, object]]:
    """Pair stored killzone high and low POIs into full session ranges."""
    grouped: dict[
        tuple[TimeFrame, datetime, datetime, str],
        dict[str, object],
    ] = {}

    for poi in pois:
        poi_type = poi.type
        if not poi_type.is_killzone:
            continue

        session = poi_type.name.rsplit("_", 1)[0].removesuffix("_KZ")
        window_start, window_end = poi_type.get_killzone_time_range(
            poi.start_time.date()
        )
        key = (poi.timeframe, window_start, window_end, session)
        bounds = grouped.setdefault(
            key,
            {
                "timeframe": poi.timeframe.value,
                "session": session,
                "start_time": int(window_start.timestamp()),
                "end_time": int(window_end.timestamp()),
                "mitigated": True,
            },
        )

        if poi_type.is_bsl:
            bounds["high_price"] = poi.high_price
        elif poi_type.is_ssl:
            bounds["low_price"] = poi.low_price

        if not poi.is_mitigated:
            bounds["mitigated"] = False

    return [
        bounds
        for _, bounds in sorted(
            grouped.items(),
            key=lambda item: (item[0][1], item[0][3]),
        )
        if "high_price" in bounds and "low_price" in bounds
    ]


def _make_app(request: ScopeRequest) -> App:
    return App(
        symbols=tuple(parse_symbol(value) for value in request.symbols),
        timeframes=tuple(parse_timeframe(value) for value in request.timeframes),
        start_date=request.start_date,
    )


def with_app(
        request: ScopeRequest,
        action: Callable[[App], _Result],
) -> _Result:
    """Run App work serially to avoid concurrent MT5 calls."""
    with _APP_LOCK:
        return action(_make_app(request))


def get_dashboard_data() -> dict[str, object]:
    """Read the dashboard snapshot through the App facade."""
    with _APP_LOCK:
        return App.get_dashboard_snapshot()



def _database_record_count(snapshot: dict[str, object], database_name: str) -> int:
    databases = snapshot.get("databases", [])
    if not isinstance(databases, list):
        return 0

    for database in databases:
        if isinstance(database, dict) and database.get("name") == database_name:
            try:
                return int(database.get("record_count", 0))
            except (TypeError, ValueError):
                return 0
    return 0


def get_relationship_module_summary() -> dict[str, int]:
    """Return stored relationship rows through the App dashboard facade."""
    with _APP_LOCK:
        snapshot = App.get_dashboard_snapshot()
    return {
        "stored_records": _database_record_count(
            snapshot,
            "Candle relationships",
        )
    }


def get_relationship_module_data(
    *,
    left_symbol: str,
    right_symbol: str,
    timeframe: str,
    limit: int = 200,
) -> dict[str, object]:
    """Return recent unified relationship records for one ordered symbol pair."""
    symbols = (
        parse_symbol(left_symbol),
        parse_symbol(right_symbol),
    )

    if any(symbol is Symbol.NONE for symbol in symbols):
        raise ValueError("Choose two tradable symbols.")
    if symbols[0] is symbols[1]:
        raise ValueError("Choose two different symbols for the pair.")

    # Match the canonical symbol ordering used when the relationships were saved.


    selected_timeframe = parse_timeframe(timeframe)

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    with _APP_LOCK:
        records, total = App.get_candle_relationship_records(
            symbols=symbols,
            timeframe=selected_timeframe,
            limit=limit,
        )

    serialized_records = [
        {
            "time": record.time.isoformat(),
            "left_trend": record.left_trend.value,
            "right_trend": record.right_trend.value,
            "has_psp": record.has_psp,
            "has_smt": record.has_smt,
            "high_smt": record.high_smt,
            "high_smt_symbol": (
                record.high_smt_symbol.value
                if record.high_smt_symbol is not None
                else None
            ),
            "high_smt_close_through": record.high_smt_close_through,
            "low_smt": record.low_smt,
            "low_smt_symbol": (
                record.low_smt_symbol.value
                if record.low_smt_symbol is not None
                else None
            ),
            "low_smt_close_through": record.low_smt_close_through,
        }
        for record in records
    ]

    return {
        "left_symbol": symbols[0].value,
        "right_symbol": symbols[1].value,
        "timeframe": selected_timeframe.value,
        "limit": limit,
        "total": total,
        "page_smt_count": sum(record.has_smt for record in records),
        "page_psp_count": sum(record.has_psp for record in records),
        "records": serialized_records,
    }


def get_shape_module_summary() -> dict[str, int]:
    """Return the number of stored unique candle geometries via App."""
    with _APP_LOCK:
        snapshot = App.get_dashboard_snapshot()
    return {
        "stored_shapes": _database_record_count(snapshot, "Candle shapes")
    }


def get_saved_shape_module_centers() -> dict[str, object]:
    """Load saved KMeans centers without retraining the model."""
    try:
        with _APP_LOCK:
            cluster_view = App.get_candle_shape_cluster_view()
    except FileNotFoundError:
        return {
            "available": False,
            "model": "KMeans",
            "cluster_count": 0,
            "centers": [],
        }

    return cluster_view




def get_candle_interaction_data(
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
) -> dict[str, object]:
    """Return closure interaction frequencies for optional market filters."""
    selected_symbol = parse_symbol(symbol) if symbol else None
    selected_timeframe = parse_timeframe(timeframe) if timeframe else None
    frequencies, total_closures = App.get_candle_interaction_frequencies(
        symbol=selected_symbol,
        timeframe=selected_timeframe,
    )

    interactions = [
        {
            "interaction_id": interaction_id,
            "occurrence_count": count,
            "share_percent": (
                round(count / total_closures * 100, 2)
                if total_closures
                else 0.0
            ),
        }
        for interaction_id, count in frequencies
    ]

    return {
        "symbol": selected_symbol.value if selected_symbol else None,
        "timeframe": selected_timeframe.value if selected_timeframe else None,
        "total_closures": total_closures,
        "unique_interactions": len(interactions),
        "interactions": interactions,
    }
def get_candle_interaction_group_data(
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
) -> dict[str, object]:
    """Return closure interaction frequencies for optional market filters."""
    selected_symbol = parse_symbol(symbol) if symbol else None
    selected_timeframe = parse_timeframe(timeframe) if timeframe else None
    frequencies, total_closures = App.get_candle_interaction_group_frequencies(
        symbol=selected_symbol,
        timeframe=selected_timeframe,
    )

    interactions = [
        {
            "group": group,
            "occurrence_count": count,
            "share_percent": (
                round(count / total_closures * 100, 2)
                if total_closures
                else 0.0
            ),
        }
        for group, count in frequencies
    ]

    return {
        "symbol": selected_symbol.value if selected_symbol else None,
        "timeframe": selected_timeframe.value if selected_timeframe else None,
        "total_closures": total_closures,
        "unique_interactions": len(interactions),
        "interactions": interactions,
    }



def get_poi_mitigation_data(
        *,
        symbol: str,
        start_time: datetime,
        end_time: datetime,
        poi_timeframe: TimeFrame | None = None,
        poi_type: POIType | None = None,
        limit: int = 100,
        offset: int = 0,
) -> dict[str, object]:
    """Fetch stored mitigation events and their linked POI metadata."""
    selected_symbol = parse_symbol(symbol)

    # datetime-local inputs represent New York wall time. Attach that zone
    # when the query omitted an explicit offset, preserving stored semantics.
    new_york = ZoneInfo("America/New_York")
    if start_time.tzinfo is None or start_time.utcoffset() is None:
        start_time = start_time.replace(tzinfo=new_york)
    if end_time.tzinfo is None or end_time.utcoffset() is None:
        end_time = end_time.replace(tzinfo=new_york)

    request = ScopeRequest(
        symbols=[selected_symbol.value],
        timeframes=[(poi_timeframe or TimeFrame.M1).value],
        start_date=start_time,
    )

    def load_events(app: App) -> dict[str, object]:
        rows, total = app.get_poi_mitigation_events(
            symbol=selected_symbol,
            start_time=start_time,
            end_time=end_time,
            poi_timeframe=poi_timeframe,
            poi_type=poi_type,
            limit=limit,
            offset=offset,
        )
        serialized: list[dict[str, object]] = []
        for event, poi, source_candle in rows:
            mit=poi.is_mitigated if poi else False
            serialized.append({
                "poi_id": event.poi_id,
                "symbol": event.symbol.value,
                "poi_type": event.poi_type.value,
                "poi_timeframe": event.poi_tf.value,
                "candle_time": event.candle_time.isoformat(),
                "poi_found": poi is not None,
                "poi_start_time": poi.start_time.isoformat() if poi else None,
                "poi_end_time": poi.end_time.isoformat() if poi else None,
                "high_price": poi.high_price if poi else None,
                "low_price": poi.low_price if poi else None,
                "open_price": poi.open_price if poi else None,
                'distance': poi.span if poi else None,
                "close_price": poi.close_price if poi else None,
                "trend": poi.trend.value if poi else None,
                "mitigation_status":'Mitigated' if  mit else None,
                "source_candle": (
                    {
                        "time": source_candle.time.isoformat(),
                        "open": source_candle.open,
                        "high": source_candle.high,
                        "low": source_candle.low,
                        "close": source_candle.close,
                    }
                    if source_candle is not None
                    else None
                ),
            })

        return {
            "events": serialized,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    return with_app(request, load_events)


def _load_chart_candles(
        app: App,
        symbol: Symbol,
        timeframe: TimeFrame,
) -> list[Candle]:
    """Load candles from the App start date through the latest available bar."""
    return app.load_candles(symbol, timeframe)


def _serialize_candles(candles: Sequence[Candle]) -> list[dict[str, object]]:
    return [
        {
            "time": int(candle.time.timestamp()),
            "time_ny": candle.time.isoformat(),
            "open": candle.open,
            "high": candle.high,
            "low": candle.low,
            "close": candle.close,
        }
        for candle in candles
    ]


def get_chart_data(
        *,
        symbol: str,
        timeframe: str,
        start_date: datetime,
) -> dict[str, object]:
    """Load OHLC candles only for the plain chart page."""
    selected_symbol = parse_symbol(symbol)
    selected_timeframe = parse_timeframe(timeframe)
    if selected_timeframe is TimeFrame.M1:
        raise ValueError("M1 is reserved for internal calculations and is unavailable in public chart views.")

    request = ScopeRequest(
        symbols=[selected_symbol.value],
        timeframes=[selected_timeframe.value],
        start_date=start_date,
    )

    def load_chart(app: App) -> dict[str, object]:
        candles = _load_chart_candles(
            app,
            selected_symbol,
            selected_timeframe,
        )
        # for ite in candles[-3:]:
        #     print(ite.time,':',f'o={ite.open:.2f},h={ite.high:.2f},l={ite.low:.2f}, c={ite.close:.2f}')
        return {"candles": _serialize_candles(candles)}

    return with_app(request, load_chart)


def get_visualization_data(
        *,
        symbol: str,
        timeframe: str,
        start_date: datetime,
        poi_timeframes: Sequence[TimeFrame] | None = None,
        poi_types: Sequence[POIType] | None = None,
        include_cisds: bool = True,
        include_pois: bool = True,
) -> dict[str, object]:
    """Load candles with stored CISDs and POIs from start_date onward."""
    selected_symbol = parse_symbol(symbol)
    selected_timeframe = parse_timeframe(timeframe)
    if selected_timeframe is TimeFrame.M1:
        raise ValueError("M1 is reserved for internal calculations and is unavailable in public visualization.")

    selected_poi_timeframes = tuple(dict.fromkeys(
        poi_timeframes
        if poi_timeframes is not None
        else (
            selected_timeframe,
            TimeFrame.M15,
            TimeFrame.D1,
            TimeFrame.W1,
        )
    ))

    if any(
            not isinstance(value, TimeFrame)
            for value in selected_poi_timeframes
    ):
        raise TypeError("poi_timeframes must contain TimeFrame values.")
    if TimeFrame.M1 in selected_poi_timeframes:
        raise ValueError("M1 POI overlays are private; choose a public timeframe.")

    if poi_types is not None and any(
            not isinstance(value, POIType)
            for value in poi_types
    ):
        raise TypeError("poi_types must contain POIType values.")

    if not isinstance(include_cisds, bool):
        raise TypeError("include_cisds must be a bool.")
    if not isinstance(include_pois, bool):
        raise TypeError("include_pois must be a bool.")

    request = ScopeRequest(
        symbols=[selected_symbol.value],
        timeframes=[selected_timeframe.value],
        start_date=start_date,
    )

    def load_visualization(app: App) -> dict[str, object]:
        candles = _load_chart_candles(
            app,
            selected_symbol,
            selected_timeframe,
        )
        result: dict[str, object] = {
            "candles": _serialize_candles(candles),
            "cisds": [],
            "pois": [],
            "killzones": [],
        }

        if not candles:
            return result

        window_start = candles[0].time
        window_end = candles[-1].time

        if include_cisds:
            cisds = CisdDB.get_in_time_range(
                symbol=selected_symbol,
                timeframe=selected_timeframe,
                start_time=window_start,
                end_time=window_end,
            )
            serialized_cisds: list[dict[str, object]] = []
            for cisd in cisds:
                if cisd.id is None or cisd.time is None or not cisd.rallies:
                    continue

                first_rally_candle = min(
                    cisd.rallies,
                    key=lambda candle: candle.time,
                )
                serialized_cisds.append(
                    {
                        "id": cisd.id,
                        "time": int(cisd.time_strict.timestamp()),
                        "time_ny": cisd.time_strict.isoformat(),
                        "start_time": int(first_rally_candle.time.timestamp()),
                        "level_price": first_rally_candle.open,
                        "direction": cisd.direction.value,
                    }
                )

            result["cisds"] = serialized_cisds

        if include_pois:
            query_poi_types = _with_killzone_siblings(poi_types)
            stored_pois = [
                poi
                for poi_timeframe in selected_poi_timeframes
                for poi in POIDB.get(
                    start_date=window_start,
                    end_date=window_end,
                    symbol=selected_symbol,
                    timeframe=poi_timeframe,
                    types=query_poi_types,
                )
            ]

            killzone_query_types = (
                POIType.get_killzone_types()
                if query_poi_types is None
                else tuple(
                    poi_type
                    for poi_type in query_poi_types
                    if poi_type.is_killzone
                )
            )
            if (
                    TimeFrame.M15 not in selected_poi_timeframes
                    and killzone_query_types
            ):
                stored_pois.extend(
                    POIDB.get(
                        start_date=window_start,
                        end_date=window_end,
                        symbol=selected_symbol,
                        timeframe=TimeFrame.M15,
                        types=killzone_query_types,
                    )
                )
        else:
            stored_pois = []

        selected_types = None if poi_types is None else set(poi_types)
        pois = [
            poi
            for poi in stored_pois
            if selected_types is None or poi.type in selected_types
        ]

        result["pois"] = [
            {
                "id": poi.id,
                "type": poi.type.value,
                "timeframe": poi.timeframe.value,
                "start_time": int(poi.start_time.timestamp()),
                "end_time":int(poi.end_time .timestamp())if poi.type.is_supply or poi.type.is_demand else int(poi.timestamp.timestamp()),
                "high_price": poi.high_price,
                "low_price": poi.low_price,
                "trend": poi.trend.value,
                "is_level": poi.is_level,
                "is_killzone": poi.type.is_killzone,
                "liquidity_side": (
                    "BSL" if poi.type.is_bsl
                    else "SSL" if poi.type.is_ssl
                    else None
                ),
                "mitigation_status": 'Mitigated' if poi.is_mitigated else 'None',
            }
            for poi in pois
            if poi.id is not None
        ]
        result["killzones"] = _serialize_killzone_ranges(stored_pois)

        return result

    return with_app(request, load_visualization)


def get_candle_analysis_data(
        *,
        timeframe: str,
        left_symbol: str,
        candle_time: datetime,
        right_symbol: str | None = None,
) -> dict[str, object]:
    """Read saved candle analysis through the App facade."""
    l_symbol = parse_symbol(left_symbol)
    selected_timeframe = parse_timeframe(timeframe)
    r_symbol = (
        parse_symbol(right_symbol)
        if right_symbol is not None else None
    )

    if not isinstance(candle_time, datetime):
        raise TypeError("candle_time must be a datetime.")

    new_york = ZoneInfo("America/New_York")
    if candle_time.tzinfo is None or candle_time.utcoffset() is None:
        candle_time = candle_time.replace(tzinfo=new_york)

    if r_symbol is l_symbol:
        raise ValueError("compare_symbol must differ from symbol.")

    request = ScopeRequest(
        symbols=[l_symbol.value],
        timeframes=[selected_timeframe.value],
        start_date=candle_time,
    )

    return with_app(
        request,
        lambda app: app.analyze_stored_candle(
            symbols=(l_symbol,) if r_symbol is None else (l_symbol, r_symbol),
            timeframe=selected_timeframe,
            candle_time=candle_time,
        ),
    )


def get_latest_candle(
        *,
        timeframe: str,
        symbol: str)->str:

    request = ScopeRequest(
        symbols=[symbol],
        timeframes=[timeframe],
        start_date=datetime.now()
    )
    return with_app(
        request,
        # Return the latest locally stored candle that has a saved analysis closure.
        lambda app: app.get_latest_candle_time(symbol=symbol,timeframe=timeframe).isoformat(),
    )

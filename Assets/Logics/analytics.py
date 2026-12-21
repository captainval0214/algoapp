from __future__ import annotations

from datetime import datetime

from Assets.Data.Helpers.candle_store import CandleStore
from Assets.Data.mt5_bridge import get_candle_and_previous_at
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Logics.logics import Logics
from Assets.Logics.prev_candle_event import PrevCandleEventScanner
from Assets.Models.candle import Candle
from Assets.Logics.time_cache import TimeCache


class Analytics:
    """Retrieve saved market data for a requested candle timestamp."""

    def __init__(self, logics: Logics) -> None:
        if not isinstance(logics, Logics):
            raise TypeError("modules must be a Modules instance.")
        self._logics = logics

    def analyze_candle(
            self,
            *,
            symbols: tuple[Symbol,...],
            timeframe: TimeFrame,
            candle_time: datetime,

    ) -> dict[str, object]:
        """Ensure the requested streams are current, then retrieve this timestamp."""
        if len(symbols) >2:
            raise LookupError("Symbols cannot be more than 2 symbols.")
        symbol=symbols[0]
        compare_symbol = symbols[1] if len(symbols) > 1 else None
        self._validate_request(
            symbol=symbol,
            timeframe=timeframe,
            candle_time=candle_time,
            compare_symbol=compare_symbol,
        )

        candle = CandleStore().get_candle(symbol=symbol, timeframe=timeframe, candle_time=candle_time)
        c,pc = get_candle_and_previous_at(candle_time=candle_time, symbol=symbol.value, timeframe=timeframe.value)



        if candle is None or c != candle:
            raise LookupError(
                f"aborting further processing, {candle_time} {symbol.value} {timeframe.value} Candle not found.")



        if candle.time != candle_time:
            raise ValueError(f"Candle time {candle_time} does not match candle_time {candle_time}")



        closure = self._logics.candle_closure.get(
            symbol=symbol,
            timeframe=timeframe,
            time=candle_time,
        )
        if closure is None:
            raise LookupError(
                f"No saved closure for {symbol.value} {timeframe.value} "
                f"at {candle_time.isoformat()}."
            )
        if closure.time != candle_time:
            raise LookupError(
                f"loaded closure for {symbol.value} {timeframe.value} @ {closure.time} does not match candle time {candle_time.isoformat()}")

        interaction = closure.interaction
        shape_record = self._logics.candle_shape().get_class(
            closure.geometry_id
        )

        shape = None
        if shape_record is not None:
            shape = {
                "id": closure.geometry_id,
                "direction": shape_record.direction.value,
                "upper_wick": shape_record.up,
                "body": shape_record.body,
                "lower_wick": shape_record.down,
            }

        relationships = self._get_relationships(
            symbol=symbol,
            compare_symbol=compare_symbol,
            timeframe=timeframe,
            candle_time=closure.time,
        )
        prev_candle_events = PrevCandleEventScanner.get_event_at(
            symbol=symbol,
            timeframe=timeframe,
            candle=candle,
            # Current timeframe is excluded by default.
        )
        prev_candle_event_data = [
            {
                "source_time": event.time.isoformat(),
                "source_timeframe": event.timeframe.value,
                "pivot": event.pivot.value,
                "level": event.level,
                "interaction_time": event.candle_time.isoformat(),
                "is_respected": event.is_respected,
            }
            for event in prev_candle_events
        ]
        poi_mitigations = self._logics.poi_mitigation_scanner(
            symbol=symbol,
        ).get_event_at(
            symbol=symbol,
            candle_tf=timeframe,
            candle=candle,
            poi_tf=None
        )
        poi_mitigation_data: list[dict[str, object]] = []

        for event in poi_mitigations:
            poi = self._logics.poi.get_by_id(event.poi_id)
            if poi is None:
                raise LookupError(
                    f"Mitigation event references missing POI {event.poi_id}."
                )

            poi_mitigation_data.append({
                "mitigated_at": event.candle_time.isoformat(),
                "poi_id": event.poi_id,
                "poi_time": poi.end_time.isoformat(),
                "type": event.poi_type.value,
                "poi_timeframe": event.poi_tf.value,
                "level_or_zone": "Zone " if poi.is_zone else "Level",
                'is_respected':event.is_respected,
                "reaction": self._logics.poi_mitigation_scanner.get_mit_interaction(
                    poi,
                    candle,
                ),
            })



        return {
            "time": candle_time.isoformat(),
            "left_symbol": symbol.value,
            'right_symbol': compare_symbol.value if compare_symbol is not None else None,
            "timeframe": timeframe.value,
            "geometry": shape,
            "relationships": relationships,
            "candle": candle.to_obj(),
            'prev_candle':pc.to_obj() if pc else None,
            "interaction": {
                "id": interaction.id,
                "high_vs_previous_high": interaction.high_vs_previous_high.value,
                "low_vs_previous_low": interaction.low_vs_previous_low.value,
                "close_vs_previous_high": interaction.close_vs_previous_high.value,
                "close_vs_previous_low": interaction.close_vs_previous_low.value,
                "open_vs_previous_high": interaction.open_vs_previous_high.value,
                "open_vs_previous_low": interaction.open_vs_previous_low.value,
            },
            "poi_mitigations":poi_mitigation_data,
            "prev_candle_events": prev_candle_event_data,
            'cluster_data':self.get_cluster_data(candle)

        }

    def _get_caches(
            self,
            symbols: tuple[Symbol, ...],
            timeframe: TimeFrame,
    ) -> dict[Symbol, TimeCache | None]:
        return {
            current_symbol: self._logics.time_cache.get(
                symbol=current_symbol,
                timeframe=timeframe,
            )
            for current_symbol in symbols
        }




    @staticmethod
    def _require_current_caches(
            *,
            caches: dict[Symbol, TimeCache | None],
            timeframe: TimeFrame,
            candle_time: datetime,
    ) -> None:
        for symbol, cache in caches.items():
            if cache is None:
                raise LookupError(
                    f"No saved cache was found for {symbol.value} "
                    f"{timeframe.value}."
                )

            if cache.last_time < candle_time:
                raise LookupError(
                    f"The {symbol.value} {timeframe.value} cache only reaches "
                    f"{cache.last_time.isoformat()}, before the requested time "
                    f"{candle_time.isoformat()}."
                )

    @staticmethod
    def _validate_request(
            *,
            symbol: Symbol,
            timeframe: TimeFrame,
            candle_time: datetime,
            compare_symbol: Symbol | None,
    ) -> None:
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise TypeError("symbol must be a tradable Symbol.")
        if not isinstance(timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if not isinstance(candle_time, datetime):
            raise TypeError("candle_time must be a datetime.")

        if compare_symbol is not None:
            if (
                    not isinstance(compare_symbol, Symbol)
                    or compare_symbol is Symbol.NONE
            ):
                raise TypeError("compare_symbol must be a tradable Symbol or None.")
            if compare_symbol is symbol:
                raise ValueError("compare_symbol must differ from symbol.")

    def _get_relationships(
            self,
            *,
            symbol: Symbol,
            compare_symbol: Symbol | None,
            timeframe: TimeFrame,
            candle_time: datetime,
    ) -> dict[str, object]:
        result: dict[str, object] = {
            "compare_symbol": (
                f"{symbol.value} <> {compare_symbol.value}"
                if compare_symbol is not None
                else None
            ),
            "smt": None,
            "psp": None,
        }

        if compare_symbol is None:
            return result

        if compare_symbol is symbol:
            raise ValueError("compare_symbol must differ from symbol.")

        # The relationship store uses canonical symbol ordering.
        symbols :tuple[Symbol,Symbol]= (symbol,compare_symbol if compare_symbol is not None else symbol)

        record = self._logics.candle_relationship.get_by_time(
            symbols=symbols,
            timeframe=timeframe,
            candle_time=candle_time,
        )
        if record is None:
            return result

        def serialize_smt(
                smt_symbol: Symbol | None,
                close_through: bool | None,
                *,
                swept: str,
        ) -> dict[str, object] | None:
            if smt_symbol is None:
                return None

            return {
                "diverging_symbol": smt_symbol.value,
                "side": (
                    "left"
                    if record is not None and smt_symbol == record.left_symbol
                    else "right"
                ),

                "swept": swept,
                "close_through": close_through,
            }

        high_smt = serialize_smt(
            record.high_smt_symbol,
            record.high_smt_close_through,
            swept="previous_high",
        )
        low_smt = serialize_smt(
            record.low_smt_symbol,
            record.low_smt_close_through,
            swept="previous_low",
        )

        if record.has_smt:
            result["smt"] = {
                "left_symbol": record.left_symbol.value,
                "right_symbol": record.right_symbol.value,
                "left_trend": record.left_trend.value,
                "right_trend": record.right_trend.value,
                "time": record.time.isoformat(),
                "high": high_smt,
                "low": low_smt,
            }

        if record.has_psp:
            result["psp"] = {
                "left_symbol": record.left_symbol.value,
                "right_symbol": record.right_symbol.value,
                "left_trend": record.left_trend.value,
                "right_trend": record.right_trend.value,
                "time": record.time.isoformat(),
            }

        return result
    def get_cluster_data(self, candle: Candle) -> dict[str, object]:
        """Return the candle's assigned cluster and all cluster centers."""
        clusterer = self._logics.candle_clusterer()
        cluster_class = int(clusterer.predict(candle))
        centers = clusterer.get_centers()

        center_rows = [
            {
                "index": int(index),
                **{
                    str(column): float(value)
                    for column, value in row.items()
                },
            }
            for index, row in centers.iterrows()
        ]

        return {
            "class": cluster_class,
            "centers": center_rows,
        }

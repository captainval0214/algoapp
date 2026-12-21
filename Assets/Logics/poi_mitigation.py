from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from Assets.Data.Helpers.poi_mitigation import POIMitigationDB
from Assets.Data.mt5_bridge import load_candles
from Assets.Enums.general import PriceInteraction
from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Models.poi_mitigation import POIMitigation
from Assets.Logics.poi import POI
from Assets.Utils.candle import sort_candles


@dataclass(frozen=True, slots=True)
class Ps:
    symbol: Symbol
    db = POIMitigationDB()

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, Symbol):
            raise TypeError("symbol must be a Symbol.")
        if self.symbol is Symbol.NONE:
            raise ValueError("symbol must be tradable.")

    def _init(
            self,
            *,
            poi_timeframe: TimeFrame | None = None,
            poi_types: Sequence[POIType] | POIType | None = None,
    ) -> tuple[list[Candle], list[POI]]:
        """Load unmitigated POIs and the required M1 candles."""
        if poi_timeframe is not None and not isinstance(poi_timeframe, TimeFrame):
            raise TypeError("poi_timeframe must be a TimeFrame or None.")

        pois = POI.get_unmitigated(
            symbol=self.symbol,
            timeframe=poi_timeframe,
            types=poi_types,
        )
        if not pois:
            return [], []

        activation_times: dict[int, datetime] = {}
        for poi in pois:
            poi_id = self._validate_poi(poi)

            activation_times[poi_id] = self._activation_time(poi)

        first_poi_time = min(activation_times.values())

        latest_mitigation_time = POIMitigationDB.get_latest_candle_time(
            self.symbol,
            timeframe=poi_timeframe,
            poi_types=poi_types,
        )

        load_start = first_poi_time
        if latest_mitigation_time is not None:
            load_start = max(load_start, latest_mitigation_time)

        candles = load_candles(
            symbol=self.symbol.value,
            timeframe=TimeFrame.M1.value,
            date_from=load_start,
        )

        return sort_candles(candles), pois

    @staticmethod
    def _validate_poi(poi: POI) -> int:
        if not isinstance(poi, POI):
            raise TypeError("poi must be a POI.")
        if poi.id is None:
            raise ValueError("A stored POI is missing its database ID.")
        return poi.id

    @staticmethod
    def _was_touched(
            poi: POI,
            candle: Candle,

    ) -> bool:
        """Private strategy implementation omitted.  was touched performs proprietary market-event analysis."""
        pass

    @staticmethod
    def _touch_range(
            poi: POI
    ) -> tuple[float, float]:
        """Private strategy implementation omitted.  touch range performs proprietary market-event analysis."""
        pass

    def _scan(
            self,
            candles: list[Candle],
            pois: list[POI]
    ) -> list[POIMitigation]:
        """Private strategy implementation omitted.  scan performs proprietary market-event analysis."""
        pass

    @staticmethod
    def _save_mitigations(
            events: list[POIMitigation],

    ) -> None:
        """Private strategy implementation omitted.  save mitigations performs proprietary market-event analysis."""
        pass

    def run(
            self,
            *,
            poi_timeframe: TimeFrame | None = None,
            poi_types: Sequence[POIType] | POIType | None = None,
    ) -> tuple[POIMitigation, ...]:
        """Private strategy implementation omitted. run performs proprietary market-event analysis."""
        pass

    @classmethod
    def get_events(
            cls,
            *,
            symbol: Symbol,
            start_time: datetime,
            end_time: datetime,
            timeframe: TimeFrame |tuple[TimeFrame]| None = None,
            poi_type: POIType | None = None,
            limit: int|None = 100,
            offset: int = 0,
    ) -> tuple[tuple[POIMitigation, ...], int]:
        """Read saved mitigation events without running the scanner."""
        return POIMitigationDB.get_window(
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            timeframe=timeframe,
            poi_type=poi_type,
            limit=limit,
            offset=offset,
        )

    @classmethod
    def get_event_at(
            cls,
            *,
            symbol: Symbol,
            candle_tf: TimeFrame,
            poi_tf: TimeFrame | tuple[TimeFrame, ...] | None,
            candle: Candle,
    ) -> tuple[POIMitigation, ...]:
        if not isinstance(symbol, Symbol) or symbol is Symbol.NONE:
            raise ValueError("symbol must be a tradable Symbol.")
        if not isinstance(candle_tf, TimeFrame):
            raise TypeError("candle_timeframe must be a TimeFrame.")
        if not isinstance(candle, Candle):
            raise TypeError("candle must be a Candle.")

        if poi_tf is None:
            selected_poi_timeframes = candle_tf.get_above(start_inclusive=True)
        elif isinstance(poi_tf, TimeFrame):
            selected_poi_timeframes = (poi_tf,)
        elif isinstance(poi_tf, tuple):
            if any(not isinstance(value, TimeFrame) for value in poi_tf):
                raise TypeError("poi_timeframes must contain only TimeFrame values.")
            selected_poi_timeframes = tuple(dict.fromkeys(poi_tf))
            if not selected_poi_timeframes:
                return ()
        else:
            raise TypeError(
                "poi_timeframes must be a TimeFrame, a tuple of TimeFrame values, or None."
            )

        # This is the M1 span covered by the supplied analysis candle.
        m1_start, m1_end = candle_tf.get_m1_time_range(candle.time)

        events = POIMitigationDB.get_by_time_range(
            m1_start_time=m1_start,
            m1_end_time=m1_end,
            symbol=symbol,
            timeframe=selected_poi_timeframes,
        )

        interactions: list[POIMitigation] = []

        for event in events:
            poi = cls._get_poi(event.poi_id)
            if poi is None:
                raise LookupError(
                    f"Mitigation event references missing POI {event.poi_id}."
                )

            if cls._activation_time(poi) >= m1_start:
                continue

            event.is_respected = cls._was_respected(poi, candle)
            interactions.append(event)

        return tuple(interactions)

    @staticmethod
    def _was_respected(poi: POI, candle: Candle) -> bool | None:
        """Private strategy implementation omitted.  was respected performs proprietary market-event analysis."""
        pass

    @staticmethod
    @lru_cache(maxsize=20_000)
    def _get_poi(poi_id: int) -> POI | None:
        return POI.get_by_id(poi_id)

    @classmethod
    def get_mit_interaction(
            cls,
            poi: POI,
            candle: Candle,
    ) -> dict[str, str | None]:
        if not isinstance(poi, POI):
            raise TypeError("poi must be a POI. not {}".format(poi))
        if not isinstance(candle, Candle):
            raise TypeError("candle must be a Candle.")

        poi_prices: dict[str, float | int | None] = {

            "high": poi.high_price,
            "low": poi.low_price,
        }
        candle_prices: dict[str, float] = {
            "open": candle.open,
            "close": candle.close,
        }

        def compare(
                candle_price: float,
                poi_price: float | int | None,
        ) -> str | None:
            if poi_price is None:
                return None
            if candle_price > poi_price:
                return PriceInteraction.AB.value
            if candle_price < poi_price:
                return PriceInteraction.BL.value
            return PriceInteraction.EQ.value

        return {
            f"candle_{candle_name}_vs_poi_{poi_name}": compare(
                candle_price,
                poi_price,
            )
            for candle_name, candle_price in candle_prices.items()
            for poi_name, poi_price in poi_prices.items()
        }

    @classmethod
    def get_by_poi_id(cls, poi_id: int) -> POIMitigation | None:
        return POIMitigationDB.get_by_poi_id(poi_id)

    @classmethod
    def get_by_symbol(cls, symbol: Symbol, tf: tuple[TimeFrame, ...] | None = None) -> tuple[POIMitigation]:
        return POIMitigationDB.get_by_symbol(symbol, timeframe=tf)

    @staticmethod
    def _activation_time(
            poi: POI,
    ) -> datetime:

        if poi.type.is_killzone:
            return poi.end_time

        time_range = poi.timeframe.get_m1_time_range(poi.end_time)
        return time_range[1]

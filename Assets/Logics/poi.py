from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from Assets.Data.Helpers.poi import POIDB
from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Models.cisd import CISD
from Assets.Models.poi import POIModel

from Assets.Utils.candle import sort_candles
from Assets.Utils.general import get_pip_size


class POI(POIModel):
    """Portfolio-safe POI view sharing validation and geometry with POIModel."""

    def to_synthetic_candle(self, cisd: CISD) -> Candle:
        """Private strategy implementation omitted. to_synthetic_candle is responsible for the to synthetic candle stage of the analysis workflow."""
        pass

    @property
    def prices(self) -> list[float]:
        """Return the POI's level or zone prices."""

        if self.is_level:
            return [self.high_price]
        return [self.low_price, self.high_price]

    @property
    def body_prices(self) -> tuple[float, float] | None:
        """Return the stored body open and close, when available."""
        if self.open_price is None or self.close_price is None:
            return None
        return self.open_price, self.close_price

    @property
    def gap_size(self) -> float:
        if self.is_level:
            return 0.0
        else:
            return abs(self.high_price - self.low_price) / get_pip_size(self.symbol)

    @property
    def is_level(self) -> bool:
        return self.type.is_ssl or self.type.is_bsl

    @property
    def is_zone(self) -> bool:
        return not self.is_level

    @property
    def size(self) -> float:
        return self.high_price - self.low_price

    # ------------------------------------------------------------------
    # Scanners
    # ------------------------------------------------------------------

    @classmethod
    def ob_from_cisd(
            cls,
            cisd: CISD,
            symbol: Symbol,
            timeframe: TimeFrame,
    ) -> POI:
        """Private strategy implementation omitted. ob_from_cisd is responsible for the ob from cisd stage of the analysis workflow."""
        pass

    @classmethod
    def scan_supply_and_demand(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_supply_and_demand is responsible for the scan supply and demand stage of the analysis workflow."""
        pass

    @classmethod
    def scan_ob(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_ob is responsible for the scan ob stage of the analysis workflow."""
        pass

    @classmethod
    def scan_fvg(
            cls,
            candles: list[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_fvg is responsible for the scan fvg stage of the analysis workflow."""
        pass

    @classmethod
    def scan_swing_highs(
            cls,
            candles: list[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_swing_highs is responsible for the scan swing highs stage of the analysis workflow."""
        pass

    @classmethod
    def scan_swing_lows(
            cls,
            candles: list[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_swing_lows is responsible for the scan swing lows stage of the analysis workflow."""
        pass

    @classmethod
    def _scan_swing_type(
            cls,
            candles: list[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            poi_type: POIType,
            save: bool,
    ) -> list[POI]:
        """Private strategy implementation omitted. _scan_swing_type is responsible for the  scan swing type stage of the analysis workflow."""
        pass

    @classmethod
    def scan_swing_points(
            cls,
            candles: list[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_swing_points is responsible for the scan swing points stage of the analysis workflow."""
        pass

    @classmethod
    def scan_killzones(
            cls,
            *,
            symbol: Symbol,
            poi_type: POIType | Sequence[POIType] | None = None,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_killzones is responsible for the scan killzones stage of the analysis workflow."""
        pass

    @classmethod
    def scan_pois(
            cls,
            candles: list[Candle],
            symbol: Symbol,
            timeframe: TimeFrame,
            _type: POIType,
            save: bool = True,
    ) -> list[POI]:
        """Private strategy implementation omitted. scan_pois is responsible for the scan pois stage of the analysis workflow."""
        pass

    @classmethod
    def _save_if_requested(
            cls,
            pois: Sequence[POI],
            save: bool,
    ) -> None:
        if save and pois:
            cls.save_many(pois)

    @staticmethod
    def _candles_after_last_poi(
            candles: list[Candle],
            last_poi: POI | None,
            *,
            lookback: int = 2,
    ) -> list[Candle]:
        ordered = sort_candles(candles)

        if last_poi is None:
            return ordered

        start_index = next(
            (
                index
                for index, candle in enumerate(ordered)
                if candle.time > last_poi.end_time
            ),
            len(ordered),
        )

        return ordered[max(0, start_index - lookback):]

    # ------------------------------------------------------------------
    # Persistence API. SQL and row conversion live in POIStore.
    # ------------------------------------------------------------------

    def save(self) -> None:
        """Save this POI, ignoring an existing matching record."""
        type(self).save_many((self,))

    @classmethod
    def save_many(cls, pois: Sequence[POI]) -> int:
        return POIDB.save_many(pois)

    @classmethod
    def get(
            cls,
            start_date: datetime | None = None,
            end_date: datetime | None = None,
            symbol: Symbol | None = None,
            timeframe: TimeFrame|tuple[TimeFrame] | None = None,
            types: Sequence[POIType] | POIType | None = None,
            start_inclusive: bool = True,
    ) -> list[POI]:
        return POIDB.get(
            start_date=start_date,
            end_date=end_date,
            symbol=symbol,
            timeframe=timeframe,
            types=types,
            start_inclusive=start_inclusive,
        )

    @classmethod
    def get_last(
            cls,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
            types: Sequence[POIType] | POIType | None = None,
            trend: Direction | None = None,
    ) -> POI | None:
        return POIDB.get_last(
            symbol=symbol,
            timeframe=timeframe,
            types=types,
            trend=trend,
        )

    @classmethod
    def get_by_id(cls, poi_id: int) -> POI:
        return POIDB.get_by_id(poi_id)

    @property
    def is_mitigated(self) -> bool:
        from Assets.Data.Helpers.poi_mitigation import POIMitigationDB

        if self.id is None:
            raise ValueError("Cannot check mitigation status for an unsaved POI.")

        return POIMitigationDB.is_mitigated(self.id)

    @classmethod
    def get_unmitigated(
            cls,
            start_date: datetime | None = None,
            end_date: datetime | None = None,
            symbol: Symbol | None = None,
            timeframe: TimeFrame | None = None,
            types: Sequence[POIType] | POIType | None = None,
    ) -> list[POI]:
        from Assets.Data.Helpers.poi_mitigation import POIMitigationDB

        candidates = cls.get(
            start_date=start_date,
            end_date=end_date,
            symbol=symbol,
            timeframe=timeframe,
            types=types,
        )
        mitigated_ids = POIMitigationDB.get_unique_poi_ids(
            symbol=symbol,
            timeframe=timeframe,
            types=types,
        )

        pois = [
            poi
            for poi in candidates
            if poi.id is None or poi.id not in mitigated_ids
        ]
        return sorted(pois, key=lambda poi: poi.end_time)

    def get_mitigation_time(self) -> datetime | None:
        from Assets.Data.Helpers.poi_mitigation import POIMitigationDB

        poid = self.id
        if poid:
            mit = POIMitigationDB.get_by_poi_id(poid)
            if mit:
                return mit.candle_time
            else:
                return None

        return None

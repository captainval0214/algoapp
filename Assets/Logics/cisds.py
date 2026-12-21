# Assets/Modules/cisds.py
from datetime import datetime

from Assets.Enums.general import Direction
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Models.cisd import CISD


from Assets.Data.Helpers.cisd import CisdDB
from collections.abc import Sequence


class CISDS:
    @staticmethod
    def _debug(message: str, enabled: bool) -> None:
        """Private strategy implementation omitted. _debug is responsible for the  debug stage of the analysis workflow."""
        pass

    @classmethod
    def _trailing_run(
            cls,
            candles: Sequence[Candle],
            direction: Direction,
    ) -> list[Candle]:
        """Private strategy implementation omitted. _trailing_run is responsible for the  trailing run stage of the analysis workflow."""
        pass

    @staticmethod
    def _replace_candles(
            destination: list[Candle],
            source: Sequence[Candle],
    ) -> None:
        """Private strategy implementation omitted. _replace_candles is responsible for the  replace candles stage of the analysis workflow."""
        pass

    @staticmethod
    def _state_summary(
            name: str,
            delivery: Sequence[Candle],
            counter: Sequence[Candle],
    ) -> str:
        """Private strategy implementation omitted. _state_summary is responsible for the  state summary stage of the analysis workflow."""
        pass

    @classmethod
    def _confirm_cisd(
            cls,
            *,
            candle: Candle,
            direction: Direction,
            delivery: list[Candle],
            counter: list[Candle],
            opposite_delivery: list[Candle],
            opposite_counter: list[Candle],
            debug: bool = False,
    ) -> CISD:
        """Private strategy implementation omitted. _confirm_cisd is responsible for the  confirm cisd stage of the analysis workflow."""
        pass

    @classmethod
    def _seed_opposite_scan(
            cls,
            *,
            cisd: CISD,
            bullish_delivery: list[Candle],
            bearish_delivery: list[Candle],
            bullish_counter: list[Candle],
            bearish_counter: list[Candle],
            debug: bool = False,
    ) -> None:
        """Private strategy implementation omitted. _seed_opposite_scan is responsible for the  seed opposite scan stage of the analysis workflow."""
        pass

    @classmethod
    def bull_delivery(
            cls,
            *,
            cd: Candle,
            counter: list[Candle],
            delv: list[Candle],
            op_delv: list[Candle],
            op_counter: list[Candle],
            debug: bool = False,
    ) -> CISD | None:
        """Private strategy implementation omitted. bull_delivery is responsible for the bull delivery stage of the analysis workflow."""
        pass

    @classmethod
    def bear_delivery(
            cls,
            *,
            cd: Candle,
            counter: list[Candle],
            delv: list[Candle],
            op_delv: list[Candle],
            op_counter: list[Candle],
            debug: bool = False,
    ) -> CISD | None:
        """Private strategy implementation omitted. bear_delivery is responsible for the bear delivery stage of the analysis workflow."""
        pass

    @classmethod
    def scan_both_cisd(
            cls,
            candles: Sequence[Candle],
            last_cisd: CISD | None = None,
            *,
            debug: bool = False,
    ) -> list[CISD]:
        """Private strategy implementation omitted. scan_both_cisd is responsible for the scan both cisd stage of the analysis workflow."""
        pass

    @classmethod
    def scan(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            *,
            debug: bool = False,
    ) -> list[CISD]:
        """Private strategy implementation omitted. scan is responsible for the scan stage of the analysis workflow."""
        pass

    @classmethod
    def init_db(cls) -> None:
        CisdDB.init_db()

    def save(self, symbol: Symbol, timeframe: TimeFrame) -> None:
        CisdDB.save(self, symbol=symbol, timeframe=timeframe)

    @classmethod
    def save_many(
            cls,
            cisds: list[CISD],
            symbol: Symbol,
            timeframe: TimeFrame,
    ) -> None:
        CisdDB.save_many(
            cisds,
            symbol=symbol,
            timeframe=timeframe,
        )

    @classmethod
    def get_all(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            start_time: datetime | None = None,
    ) -> list[CISD]:
        return CisdDB.get_all(
            symbol=symbol,
            timeframe=timeframe,
            start_time=start_time,

        )

    @classmethod
    def get_all_in_window(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            start_time: datetime | None = None,
    ) -> list[CISD]:
        """Read saved records without private strategy-time filtering."""
        return cls.get_all(
            symbol=symbol,
            timeframe=timeframe,
            start_time=start_time,
        )
    @classmethod
    def get_in_time_range(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            start_time: datetime,
            end_time: datetime,
    ) -> list[CISD]:
        return CisdDB.get_in_time_range(
            symbol=symbol,
            timeframe=timeframe,
            start_time=start_time,
            end_time=end_time,
        )

    @classmethod
    def get_last(
            cls,
            symbol: Symbol,
            timeframe: TimeFrame,
            direction: Direction | None = None,
    ) -> CISD | None:
        return CisdDB.get_last(
            symbol=symbol,
            timeframe=timeframe,
            direction=direction,
        )

    @classmethod
    def get_by_id(cls, cisd_id: int) -> CISD | None:
        return CisdDB.get_by_id(cisd_id)

    @classmethod
    def get_metadata_by_ids(
            cls,
            cisd_ids: Sequence[int],
    ) -> dict[int, tuple[Symbol, TimeFrame, datetime]]:
        """Return scope and confirmation times without rebuilding rallies."""
        return CisdDB.get_metadata_by_ids(cisd_ids)

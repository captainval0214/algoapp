from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from Assets.Data.Helpers.candle_relationship import CandleRelationshipStore
from Assets.Enums.symbol import Symbol
from Assets.Enums.timeframes import TimeFrame
from Assets.Models.candle import Candle
from Assets.Models.candle_relationship import CandleRelationshipRecord
from Assets.Models.symbol_group import CandlePair


@dataclass(frozen=True, slots=True)
class CandleRelationship:
    pairs: tuple[CandlePair, ...]

    def __post_init__(self) -> None:
        try:
            pairs = tuple(self.pairs)
        except TypeError as exc:
            raise TypeError(
                "pairs must be an iterable of CandlePair objects."
            ) from exc

        object.__setattr__(self, "pairs", pairs)

        if any(not isinstance(pair, CandlePair) for pair in pairs):
            raise TypeError("pairs must contain only CandlePair objects.")

        if len(pairs) < 2:
            return

        first_pair = pairs[0]

        for previous, current in zip(pairs, pairs[1:]):
            if current.symbols != first_pair.symbols:
                raise ValueError(
                    "All pairs must use the same ordered symbols."
                )
            if current.timeframe is not first_pair.timeframe:
                raise ValueError("All pairs must use the same timeframe.")

            try:
                is_increasing = current.time > previous.time
            except TypeError as exc:
                raise ValueError(
                    "Pair timestamps must be comparable."
                ) from exc

            if not is_increasing:
                raise ValueError(
                    "Pairs must be in strictly increasing time order."
                )

    @classmethod
    def from_candles(
        cls,
        *,
        candles: tuple[Sequence[Candle], Sequence[Candle]],
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
    ) -> CandleRelationship:
        """Private strategy implementation omitted. from_candles is responsible for the from candles stage of the analysis workflow."""
        pass


    @classmethod
    def load_for_scan(
            cls,
            *,
            symbols: tuple[Symbol, Symbol],
            timeframe: TimeFrame,
    ) -> CandleRelationship:
        """Private strategy implementation omitted. load_for_scan is responsible for the load for scan stage of the analysis workflow."""
        pass


    @staticmethod
    def _make_record(
        *,
        previous: CandlePair | None,
        current: CandlePair,
    ) -> CandleRelationshipRecord:
        """Private strategy implementation omitted. _make_record is responsible for the  make record stage of the analysis workflow."""
        pass

    def _build_records(
        self,
        pairs: Sequence[CandlePair],
    ) -> list[CandleRelationshipRecord]:
        """Private strategy implementation omitted. _build_records is responsible for the  build records stage of the analysis workflow."""
        pass

    def _pairs_from(
        self,
        start_time: datetime | None,
    ) -> tuple[CandlePair, ...]:
        """Private strategy implementation omitted. _pairs_from is responsible for the  pairs from stage of the analysis workflow."""
        pass

    def scan(self, *, save: bool = True) -> list[CandleRelationshipRecord]:
        """Private strategy implementation omitted. scan is responsible for the scan stage of the analysis workflow."""
        pass

    @staticmethod
    def get_last_time(
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
    ) -> datetime | None:
        """Return the latest stored pair timestamp, including no-signal pairs."""
        return CandleRelationshipStore.get_last_time(
            symbols=symbols,
            timeframe=timeframe,
        )

    @staticmethod
    def get_recent(
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        limit: int = 200,
    ) -> tuple[tuple[CandleRelationshipRecord, ...], int]:
        """Return recent unified relationship rows and the total row count."""
        return CandleRelationshipStore.get_recent(
            symbols=symbols,
            timeframe=timeframe,
            limit=limit,
        )
    @staticmethod
    def get_recent_event(
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        limit: int = 200,
    ) -> tuple[tuple[CandleRelationshipRecord, ...], int]:
        """Return recent unified relationship rows and the total row count."""
        return CandleRelationshipStore.get_recent_events(
            symbols=symbols,
            timeframe=timeframe,
            limit=limit,
        )

    @staticmethod
    def get_by_time(
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        candle_time: datetime,
    ) -> CandleRelationshipRecord | None:
        return CandleRelationshipStore.get_by_time(
            symbols=symbols,
            timeframe=timeframe,
            time=candle_time,
        )

    @staticmethod
    def get_smt_by_time(
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        time: datetime,
    ) -> CandleRelationshipRecord | None:
        """Compatibility lookup; SMT is derived from the unified record."""
        record = CandleRelationship.get_by_time(
            symbols=symbols,
            timeframe=timeframe,
            candle_time=time,
        )
        return record if record is not None and record.has_smt else None

    @staticmethod
    def get_psp_by_time(
        *,
        symbols: tuple[Symbol, Symbol],
        timeframe: TimeFrame,
        time: datetime,
    ) -> CandleRelationshipRecord | None:
        """Compatibility lookup; PSP is derived from the candle trends."""
        record = CandleRelationship.get_by_time(
            symbols=symbols,
            timeframe=timeframe,
            candle_time=time,
        )
        return record if record is not None and record.has_psp else None

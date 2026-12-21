from typing import ClassVar
from Assets.Models.candle import Candle
from Assets.Logics.candle_closure import CandleClosure
from Assets.Logics.candle_clusterer import CandleClusterer
from Assets.Logics.candle_shape import CandleShape
from Assets.Models.cisd import CISD
from Assets.Logics.cisds import CISDS
from Assets.Logics.poi import POI
from Assets.Logics.prev_candle_event import PrevCandleEventScanner
from Assets.Logics.candle_relationship import CandleRelationship
from Assets.Logics.poi_mitigation import Ps
from Assets.Logics.time_cache import TimeCache


class Logics:
    candle: ClassVar[type[Candle]] = Candle

    candle_closure: ClassVar[type[CandleClosure]] = CandleClosure
    candle_clusterer: ClassVar[type[CandleClusterer]] = CandleClusterer
    candle_shape: ClassVar[type[CandleShape]] = CandleShape

    cisds: ClassVar[type[CISDS]] = CISDS
    cisd: ClassVar[type[CISD]] = CISD
    poi: ClassVar[type[POI]] = POI
    candle_relationship: ClassVar[type[CandleRelationship]] = CandleRelationship
    poi_mitigation_scanner: ClassVar[type[Ps]] = Ps
    prev_candle_event_scanner:ClassVar[type[PrevCandleEventScanner]] = PrevCandleEventScanner
    time_cache: ClassVar[type[TimeCache]] = TimeCache

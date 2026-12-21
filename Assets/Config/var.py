# Assets/Config/var.py
from datetime import datetime, timezone
from dataclasses import dataclass

try:
    import MetaTrader5 as Mt5
except ImportError:
    Mt5 = None






START_DATE: datetime =datetime(2026, 11, 1, tzinfo=timezone.utc)
@dataclass(frozen=True, slots=True)
class GlobalVars:
    candle_shape_precision: int = 2
    kmeans_n_clusters: int = 12

    def __post_init__(self) -> None:
        self._validate_integer(
            self.candle_shape_precision,
            "candle_shape_precision",
            minimum=0,
        )
        self._validate_integer(
            self.kmeans_n_clusters,
            "kmeans_n_clusters",
            minimum=1,
        )

    @staticmethod
    def _validate_integer(value: int, name: str, *, minimum: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer.")
        if value < minimum:
            raise ValueError(f"{name} must be at least {minimum}.")

    @property
    def precision(self) -> int:
        return self.candle_shape_precision

    @property
    def n_clusters(self) -> int:
        return self.kmeans_n_clusters


GLOBAL_VARS = GlobalVars()


TIMEFRAME_MAP = {
        "M1": getattr(Mt5, "TIMEFRAME_M1", "M1") if Mt5 is not None else "M1",
        "M2": getattr(Mt5, "TIMEFRAME_M2", "M2") if Mt5 is not None else "M2",
        "M3": getattr(Mt5, "TIMEFRAME_M3", "M3") if Mt5 is not None else "M3",
        "M4": getattr(Mt5, "TIMEFRAME_M4", "M4") if Mt5 is not None else "M4",
        "M5": getattr(Mt5, "TIMEFRAME_M5", "M5") if Mt5 is not None else "M5",
        "M6": getattr(Mt5, "TIMEFRAME_M6", "M6") if Mt5 is not None else "M6",
        "M10": getattr(Mt5, "TIMEFRAME_M10", "M10") if Mt5 is not None else "M10",
        "M12": getattr(Mt5, "TIMEFRAME_M12", "M12") if Mt5 is not None else "M12",
        "M15": getattr(Mt5, "TIMEFRAME_M15", "M15") if Mt5 is not None else "M15",
        "M20": getattr(Mt5, "TIMEFRAME_M20", "M20") if Mt5 is not None else "M20",
        "M30": getattr(Mt5, "TIMEFRAME_M30", "M30") if Mt5 is not None else "M30",
        "H1": getattr(Mt5, "TIMEFRAME_H1", "H1") if Mt5 is not None else "H1",
        "H2": getattr(Mt5, "TIMEFRAME_H2", "H2") if Mt5 is not None else "H2",
        "H3": getattr(Mt5, "TIMEFRAME_H3", "H3") if Mt5 is not None else "H3",
        "H4": getattr(Mt5, "TIMEFRAME_H4", "H4") if Mt5 is not None else "H4",
        "H6": getattr(Mt5, "TIMEFRAME_H6", "H6") if Mt5 is not None else "H6",
        "H8": getattr(Mt5, "TIMEFRAME_H8", "H8") if Mt5 is not None else "H8",
        "H12": getattr(Mt5, "TIMEFRAME_H12", "H12") if Mt5 is not None else "H12",
        "D1": getattr(Mt5, "TIMEFRAME_D1", "D1") if Mt5 is not None else "D1",
        "W1": getattr(Mt5, "TIMEFRAME_W1", "W1") if Mt5 is not None else "W1",
        "MN1": getattr(Mt5, "TIMEFRAME_MN1", "MN1") if Mt5 is not None else "MN1",
    }

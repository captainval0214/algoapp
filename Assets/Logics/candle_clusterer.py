"""Portfolio-safe cluster result interface. Training stays in private Modules."""
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from Assets.Config.db_path import CANDLE_SHAPE_MODEL_DIR
from Assets.Config.var import GLOBAL_VARS
from Assets.Models.candle import Candle
from Assets.Models.geometry import Geometry


class CandleClusterer:
    REQUIRED_COLUMNS = ("up", "body", "down")

    def __init__(self, model_path: str | Path | None = None) -> None:
        self._precision = GLOBAL_VARS.precision
        self._n_clusters = GLOBAL_VARS.n_clusters
        self._validate_precision(self._precision)
        self._validate_positive_integer(self._n_clusters, "n_clusters")

        self._scale = 10 ** self._precision
        self._uses_default_path = model_path is None
        self._model_path = (
            self.model_path_for(self._precision, self._n_clusters)
            if model_path is None
            else Path(model_path).expanduser().resolve()
        )
        self._model = self._load_model()

        if self._uses_default_path and self.n_clusters != self._n_clusters:
            raise ValueError(
                f"Expected a {self._n_clusters}-cluster model at "
                f"{self._model_path}, but it contains {self.n_clusters} clusters."
            )

    @staticmethod
    def _validate_precision(precision: int) -> None:
        if isinstance(precision, bool) or not isinstance(precision, int):
            raise TypeError("precision must be an integer.")
        if precision < 0:
            raise ValueError("precision cannot be negative.")

    @staticmethod
    def _validate_positive_integer(value: int, name: str) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer.")
        if value < 1:
            raise ValueError(f"{name} must be at least 1.")

    @classmethod
    def model_path_for(cls, precision: int, n_clusters: int) -> Path:
        """Return the saved KMeans path for the supplied settings."""
        cls._validate_precision(precision)
        cls._validate_positive_integer(n_clusters, "n_clusters")
        model_directory = Path(CANDLE_SHAPE_MODEL_DIR).expanduser().resolve()
        return model_directory / f"candle_shape_p{precision}_k{n_clusters}.joblib"

    @classmethod
    def _validate_model(cls, model: Any) -> None:
        if not callable(getattr(model, "predict", None)):
            raise TypeError("Model must provide a predict method.")

        centers = getattr(model, "cluster_centers_", None)
        if centers is None:
            raise TypeError("Model must be fitted and contain cluster centers.")

        centers = np.asarray(centers)
        if (
                centers.ndim != 2
                or centers.shape[0] < 1
                or centers.shape[1] != len(cls.REQUIRED_COLUMNS)
        ):
            raise ValueError(
                "Model must have at least one cluster and exactly three "
                "features: up, body, and down."
            )
        if not np.isfinite(centers).all():
            raise ValueError("Model cluster centers must be finite.")

    def _load_model(self) -> KMeans:
        if not self._model_path.exists():
            raise FileNotFoundError(f"Cluster model not found: {self._model_path}")
        if not self._model_path.is_file():
            raise ValueError(f"Cluster model path is not a file: {self._model_path}")

        model = joblib.load(self._model_path)
        self._validate_model(model)
        return model

    def reload(self) -> None:
        """Reload the model from its current path."""
        self._model = self._load_model()

    @property
    def n_clusters(self) -> int:
        return int(np.asarray(self._model.cluster_centers_).shape[0])

    def _geometry_features(self, geometries: Sequence[Geometry]) -> pd.DataFrame:
        if any(not isinstance(geometry, Geometry) for geometry in geometries):
            raise TypeError("All items must be Geometry objects.")
        if any(
                geometry.up + geometry.body + geometry.down != self._scale
                for geometry in geometries
        ):
            raise ValueError("Geometry values do not match the configured precision.")

        return pd.DataFrame(
            [
                [
                    geometry.up / self._scale,
                    geometry.body / self._scale,
                    geometry.down / self._scale,
                ]
                for geometry in geometries
            ],
            columns=self.REQUIRED_COLUMNS,
        )

    @staticmethod
    def _candle_geometry(candle: Candle) -> Geometry:
        if not isinstance(candle, Candle):
            raise TypeError("candle must be a Candle.")
        return Geometry.from_candle(candle)

    def predict(self, candle: Candle) -> int:
        """Return the KMeans cluster ID for one candle."""
        features = self._geometry_features([self._candle_geometry(candle)])
        return int(self._model.predict(features)[0])

    def get_centers(self) -> pd.DataFrame:
        """Return KMeans centers as percentages."""
        return (
            pd.DataFrame(
                self._model.cluster_centers_,
                columns=self.REQUIRED_COLUMNS,
            )
            .mul(100)
            .round(2)
        )

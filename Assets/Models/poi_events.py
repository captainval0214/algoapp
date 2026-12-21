from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from typing import TYPE_CHECKING, Literal

from Assets.Enums.poi import POIType
from Assets.Enums.timeframes import TimeFrame

if TYPE_CHECKING:
    from Assets.Models.poi import POIModel


PoiGroup = Literal["line", "zone", "fvg",'ob','SnD']
POI_GROUPS: tuple[PoiGroup, ...] = ("line", "zone", "fvg",'ob','SnD')


# Override the POI object's default level/zone classification when needed.
POI_GROUP_OVERRIDES: dict[POIType, PoiGroup] = {
    POIType.FVG: "fvg",
    POIType.OB:'ob',
    POIType.SUPPLY:'SnD',
    POIType.DEMAND:'SnD'
}


def poi_group_for(poi: POIModel) -> PoiGroup:
    """Classify a POI, with explicit overrides taking precedence."""
    if not isinstance(poi.type, POIType):
        raise TypeError("poi.type must be a POIType.")

    override = POI_GROUP_OVERRIDES.get(poi.type)
    if override is not None:
        return override

    if poi.is_level:
        return "line"
    if poi.is_zone:
        return "zone"

    raise ValueError(f"Unsupported POI category: {poi.type.value}")


@dataclass(frozen=True, slots=True)
class PoiScoreRule:
    """Score contribution for each POI relation and reaction combination."""

    aligned_respected: int = 1
    aligned_disrespected: int = -1
    opposed_respected: int = -1
    opposed_disrespected: int = 1

    def __post_init__(self) -> None:
        scores = (
            self.aligned_respected,
            self.aligned_disrespected,
            self.opposed_respected,
            self.opposed_disrespected,
        )
        if any(not isfinite(score) for score in scores):
            raise ValueError("Score rule values must be finite.")

    def score(self, *, aligned: bool, respected: bool) -> float:
        if aligned:
            return (
                self.aligned_respected
                if respected
                else self.aligned_disrespected
            )

        return (
            self.opposed_respected
            if respected
            else self.opposed_disrespected
        )


DEFAULT_SCORE_RULE = PoiScoreRule()

GROUP_SCORE_RULES: dict[PoiGroup, PoiScoreRule] = {
    group: DEFAULT_SCORE_RULE for group in POI_GROUPS
}

# A POI type rule overrides its group's rule.
POI_TYPE_SCORE_RULES: dict[POIType, PoiScoreRule] = {}


@dataclass(slots=True, kw_only=True)
class PoiEvent:
    timeframe: TimeFrame
    poi_group: PoiGroup
    score: int = field(default=0, init=False)
    count: int = field(default=0, init=False)

    _positive_events: int = field(default=0, init=False, repr=False)
    _negative_events: int = field(default=0, init=False, repr=False)
    _neutral_events: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.timeframe, TimeFrame):
            raise TypeError("timeframe must be a TimeFrame.")
        if self.poi_group not in POI_GROUPS:
            raise ValueError(f"Unsupported POI group: {self.poi_group!r}")

    def add_event(
        self,
        *,
        aligned: bool,
        is_respected: bool | None,
        poi_type: POIType | None = None,
    ) -> bool:
        if not isinstance(aligned, bool):
            raise TypeError("aligned must be a bool.")
        if is_respected is None:
            return False
        if not isinstance(is_respected, bool):
            raise TypeError("is_respected must be a bool or None.")
        if poi_type is not None and not isinstance(poi_type, POIType):
            raise TypeError("poi_type must be a POIType or None.")

        rule = (
            POI_TYPE_SCORE_RULES.get(poi_type)
            if poi_type is not None
            else None
        )
        if rule is None:
            rule = GROUP_SCORE_RULES[self.poi_group]

        contribution = rule.score(
            aligned=aligned,
            respected=is_respected,
        )

        self.score += contribution
        self.count += 1

        if contribution > 0:
            self._positive_events += 1
        elif contribution < 0:
            self._negative_events += 1
        else:
            self._neutral_events += 1

        return True

    @property
    def feature_prefix(self) -> str:
        return f"{self.timeframe.value.lower()}_{self.poi_group}"

    @property
    def score_rate(self) -> float | None:
        """Average score contribution per known event."""
        return self.score / self.count if self.count else None

    @property
    def positive_events(self) -> int:
        return self._positive_events

    @property
    def negative_events(self) -> int:
        return self._negative_events

    @property
    def neutral_events(self) -> int:
        return self._neutral_events

    def to_features(self) -> dict[str, int | float]:
        return {
            f"{self.feature_prefix}_score": self.score,
            f"{self.feature_prefix}_count": self.count,
        }

    def to_dict(self) -> dict[str, str | int | float | None]:
        return {
            "timeframe": self.timeframe.value,
            "poi_group": self.poi_group,
            "score": self.score,
            "count": self.count,
            "positive_events": self.positive_events,
            "negative_events": self.negative_events,
            "neutral_events": self.neutral_events,
            "score_rate": self.score_rate,
        }
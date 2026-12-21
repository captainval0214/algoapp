from __future__ import annotations

from dataclasses import dataclass

from Assets.Enums.general import Direction
from Assets.Models.candle import Candle
from Assets.Config.var import GLOBAL_VARS

@dataclass(frozen=True, slots=True)
class Geometry:
    up: int
    body: int
    down: int
    direction: Direction

    @property
    def id(self) -> str:
        return (
            f"{self.direction.prefix}-"
            f"{self.up:02d}-{self.body:02d}-{self.down:02d}"
        )

    @classmethod
    def from_candle(
        cls,
        candle: Candle,
    ) -> Geometry:
        _precision=GLOBAL_VARS.precision
        """Convert candle proportions to integer units."""
        if not isinstance(candle, Candle):
            raise TypeError("candle must be a Candle.")

        if isinstance(_precision, bool) or not isinstance(_precision, int):
            raise TypeError("_precision must be an integer.")

        if _precision < 0:
            raise ValueError("_precision cannot be negative.")

        scale = 10**_precision
        ratios = (
            candle.up_ratio,
            candle.body_ratio,
            candle.down_ratio,
        )
        components = [round(ratio * scale) for ratio in ratios]

        # Correct rounding so the components sum to the configured scale.
        difference = scale - sum(components)
        if difference:
            largest_index = max(
                range(len(ratios)),
                key=lambda index: ratios[index],
            )
            components[largest_index] += difference

        up, body, down = components

        return cls(
            up=up,
            body=body,
            down=down,
            direction=candle.direction,
        )
from __future__ import annotations

from dataclasses import dataclass

from Assets.Enums.general import Direction, PriceInteraction
from Assets.Models.candle import Candle


OTHER_GROUP = "OTHER"


@dataclass(frozen=True, slots=True)
class CandleInteraction:
    """The six categorical price relationships to the preceding candle."""

    high_vs_previous_high: PriceInteraction
    low_vs_previous_low: PriceInteraction
    close_vs_previous_high: PriceInteraction
    close_vs_previous_low: PriceInteraction
    open_vs_previous_high: PriceInteraction
    open_vs_previous_low: PriceInteraction

    def __post_init__(self) -> None:
        relations = (
            self.high_vs_previous_high,
            self.low_vs_previous_low,
            self.close_vs_previous_high,
            self.close_vs_previous_low,
            self.open_vs_previous_high,
            self.open_vs_previous_low,
        )
        if any(not isinstance(value, PriceInteraction) for value in relations):
            raise TypeError(
                "All price comparisons must be PriceInteraction values."
            )

    @property
    def id(self) -> str:
        """Return the six-part, direction-independent pattern ID."""
        return "-".join(
            (
                self.high_vs_previous_high.value,
                self.low_vs_previous_low.value,
                self.close_vs_previous_high.value,
                self.close_vs_previous_low.value,
                self.open_vs_previous_high.value,
                self.open_vs_previous_low.value,
            )
        )

    @property
    def group(self) -> str:
        return get_group_by_id(self.id)

    @property
    def description(self) -> str:
        return (
            "Candle Interaction\n"
            "------------------------------\n"
            f"High vs Previous High:  {self.high_vs_previous_high.value}\n"
            f"Low vs Previous Low:    {self.low_vs_previous_low.value}\n"
            f"Close vs Previous High: {self.close_vs_previous_high.value}\n"
            f"Close vs Previous Low:  {self.close_vs_previous_low.value}\n"
            f"Open vs Previous High:  {self.open_vs_previous_high.value}\n"
            f"Open vs Previous Low:   {self.open_vs_previous_low.value}"
        )

    @staticmethod
    def _compare(value: float, reference: float) -> PriceInteraction:
        if value < reference:
            return PriceInteraction.BL
        if value > reference:
            return PriceInteraction.AB
        return PriceInteraction.EQ

    @classmethod
    def from_candles(
        cls,
        previous: Candle,
        current: Candle,
    ) -> CandleInteraction:
        if not isinstance(previous, Candle):
            raise TypeError("previous must be a Candle.")
        if not isinstance(current, Candle):
            raise TypeError("current must be a Candle.")

        try:
            if current.time <= previous.time:
                raise ValueError("current must come after previous.")
        except TypeError as exc:
            raise ValueError("Candle timestamps must be comparable.") from exc

        return cls(
            high_vs_previous_high=cls._compare(current.high, previous.high),
            low_vs_previous_low=cls._compare(current.low, previous.low),
            close_vs_previous_high=cls._compare(current.close, previous.high),
            close_vs_previous_low=cls._compare(current.close, previous.low),
            open_vs_previous_high=cls._compare(current.open, previous.high),
            open_vs_previous_low=cls._compare(current.open, previous.low),
        )

    @staticmethod
    def get_by_id(interaction_id: str) -> CandleInteraction:
        """Parse a six-part ID; also accept legacy IDs ending in direction."""
        if not isinstance(interaction_id, str):
            raise TypeError("interaction_id must be a string.")

        parts = interaction_id.split("-")

        if len(parts) == 7:
            try:
                Direction(parts[6])
            except ValueError as exc:
                raise ValueError(
                    f"Invalid legacy candle interaction ID: {interaction_id!r}."
                ) from exc
            parts = parts[:6]

        if len(parts) != 6:
            raise ValueError(
                "interaction_id must contain six price relationships."
            )

        try:
            return CandleInteraction(
                high_vs_previous_high=PriceInteraction(parts[0]),
                low_vs_previous_low=PriceInteraction(parts[1]),
                close_vs_previous_high=PriceInteraction(parts[2]),
                close_vs_previous_low=PriceInteraction(parts[3]),
                open_vs_previous_high=PriceInteraction(parts[4]),
                open_vs_previous_low=PriceInteraction(parts[5]),
            )
        except ValueError as exc:
            raise ValueError(
                f"Invalid candle interaction ID: {interaction_id!r}."
            ) from exc


def get_group_by_id(interaction_id: str) -> str:
    """Group an interaction by which previous-candle levels it swept and closed beyond."""
    interaction = CandleInteraction.get_by_id(interaction_id)

    swept_high = interaction.high_vs_previous_high is PriceInteraction.AB
    swept_low = interaction.low_vs_previous_low is PriceInteraction.BL

    closed_above = interaction.close_vs_previous_high is PriceInteraction.AB
    closed_below = interaction.close_vs_previous_low is PriceInteraction.BL
    closed_inside = (
        interaction.close_vs_previous_high
        in (PriceInteraction.BL, PriceInteraction.EQ)
        and interaction.close_vs_previous_low
        in (PriceInteraction.AB, PriceInteraction.EQ)
    )

    # Prioritize two-sided sweeps before single-side patterns.
    if swept_high and swept_low:
        if closed_above:
            return "SWP_UP"
        if closed_below:
            return "SWP_DN"
        if closed_inside:
            return "SWP_IN"
        return OTHER_GROUP

    if swept_high and closed_above:
        return "CONT_UP"
    if swept_low and closed_below:
        return "CONT_DN"
    if swept_low and closed_inside:
        return "CRT_LO"
    if swept_high and closed_inside:
        return "CRT_HI"

    # Equality at a previous boundary counts as contained, not a sweep.
    contained_high = interaction.high_vs_previous_high in (
        PriceInteraction.BL,
        PriceInteraction.EQ,
    )
    contained_low = interaction.low_vs_previous_low in (
        PriceInteraction.AB,
        PriceInteraction.EQ,
    )
    if contained_high and contained_low:
        return "INS"

    return OTHER_GROUP
from enum import StrEnum


class CandleRelationshipType(StrEnum):
    SMT = "SMT"
    PSP = "PSP"
    NONE = "NONE"

    @property
    def is_smt(self) -> bool:
        return self is CandleRelationshipType.SMT

    @property
    def is_psp(self) -> bool:
        return self is CandleRelationshipType.PSP

    @property
    def is_none(self) -> bool:
        return self is CandleRelationshipType.NONE
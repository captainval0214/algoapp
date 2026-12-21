from datetime import datetime

from pydantic import BaseModel, Field


class ScopeRequest(BaseModel):
    symbols: list[str] = Field(min_length=1)
    timeframes: list[str] = Field(min_length=1)
    start_date: datetime


class POIScanRequest(ScopeRequest):
    poi_types: list[str] | None = None
    save: bool = True


class MitigationScanRequest(ScopeRequest):
    poi_timeframe: str | None = None
    poi_types: list[str] | str | None = None


class ReferencePOIScanRequest(ScopeRequest):
    poi_types: list[str] | None = None
    start_tf: str
    add_timeframes: bool = True


class ValidationWorkflowRequest(BaseModel):
    symbols: list[str] = Field(min_length=2, max_length=2)
    trade_timeframes: list[str] = Field(
        default_factory=lambda: ["M3", "M5"],
        min_length=1,
    )
    start_date: datetime

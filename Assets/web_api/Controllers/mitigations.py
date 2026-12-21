from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query

from Assets.web_api.services.app_gateway import (
    get_poi_mitigation_data,
    parse_poi_type,
    parse_timeframe,
)


router = APIRouter(prefix="/api/mitigations", tags=["POI Mitigations"])


@router.get("")
def mitigations(
    symbol: str = "EURUSD",
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    poi_timeframe: str | None = None,
    poi_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    now = datetime.now(ZoneInfo("America/New_York")).replace(
        second=0,
        microsecond=0,
    )
    selected_end = end_time or now
    selected_start = start_time or (selected_end - timedelta(days=30))

    try:
        return get_poi_mitigation_data(
            symbol=symbol,
            start_time=selected_start,
            end_time=selected_end,
            poi_timeframe=parse_timeframe(poi_timeframe) if poi_timeframe else None,
            poi_type=parse_poi_type(poi_type) if poi_type else None,
            limit=limit,
            offset=offset,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

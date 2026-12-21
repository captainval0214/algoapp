# Assets\web_api\Controllers\visualization.py

from datetime import datetime
from fastapi import APIRouter, HTTPException, Query

from Assets.web_api.services.app_gateway import (
    get_visualization_data,
    parse_poi_type,
    parse_timeframe,
)


router = APIRouter(prefix="/api/visualization", tags=["Visualization"])


@router.get("")
def visualization(
    symbol: str,
    timeframe: str,
    start_date: datetime,
    poi_timeframes: list[str] | None = Query(default=None),
    poi_types: list[str] | None = Query(default=None),
    include_cisds: bool = True,
    include_pois: bool = True,
) -> dict:
    try:
        selected_timeframes = (
            tuple(parse_timeframe(value) for value in poi_timeframes)
            if poi_timeframes is not None
            else None
        )
        selected_types = (
            tuple(parse_poi_type(value) for value in poi_types)
            if poi_types is not None
            else None
        )
        return get_visualization_data(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            poi_timeframes=selected_timeframes,
            poi_types=selected_types,
            include_cisds=include_cisds,
            include_pois=include_pois,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

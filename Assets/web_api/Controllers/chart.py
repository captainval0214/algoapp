from datetime import datetime

from fastapi import APIRouter, HTTPException

from Assets.Config.var import START_DATE
from Assets.web_api.services.app_gateway import get_chart_data

router = APIRouter(prefix="/api/chart", tags=["Chart"])


@router.get("")
def chart(
    symbol: str,
    timeframe: str,
    start_date: datetime | None = None,
) -> dict:
    effective_start_date: datetime

    if start_date is None:
        effective_start_date = START_DATE
    else:
        effective_start_date = start_date

    try:
        return get_chart_data(
            symbol=symbol,
            timeframe=timeframe,
            start_date=effective_start_date,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
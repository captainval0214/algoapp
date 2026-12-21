from fastapi import APIRouter, HTTPException

from Assets.web_api.services.app_gateway import get_candle_interaction_data, get_candle_interaction_group_data

router = APIRouter(prefix="/api/interactions", tags=["Candle Interactions"])


@router.get("")
def interactions(
    symbol: str | None = None,
    timeframe: str | None = None,
) -> dict[str, object]:
    try:
        return get_candle_interaction_data(
            symbol=symbol,
            timeframe=timeframe,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.get("/group")
def interactions_groups(
    symbol: str | None = None,
    timeframe: str | None = None,
) -> dict[str, object]:
    try:
        return get_candle_interaction_group_data(
            symbol=symbol,
            timeframe=timeframe,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

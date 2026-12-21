from fastapi import APIRouter, HTTPException, Query

from Assets.web_api.services.app_gateway import (
    get_relationship_module_data,
    get_relationship_module_summary,
)


router = APIRouter(prefix="/api/relationships", tags=["Relationships"])


@router.get("/summary")
def relationship_summary() -> dict[str, int]:
    return get_relationship_module_summary()


@router.get("/data")
def relationship_data(
    left_symbol: str,
    right_symbol: str,
    timeframe: str,
    limit: int = Query(default=200, ge=1, le=500),
) -> dict[str, object]:
    try:
        return get_relationship_module_data(
            left_symbol=left_symbol,
            right_symbol=right_symbol,
            timeframe=timeframe,
            limit=limit,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

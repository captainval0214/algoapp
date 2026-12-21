# c
from datetime import datetime
import logging

from fastapi import APIRouter, HTTPException

from Assets.web_api.services.app_gateway import get_candle_analysis_data, get_latest_candle

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/candle-analysis", tags=["Candle Analysis"])


@router.get("")
def analytics(
        timeframe: str,
        left_symbol: str,
        candle_time: datetime,
        right_symbol: str | None = None,
) -> dict:
    try:
        return get_candle_analysis_data(
            left_symbol=left_symbol,
            right_symbol=right_symbol,
            timeframe=timeframe,
            candle_time=candle_time,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Candle analysis failed")
        raise HTTPException(status_code=500, detail="Candle analysis could not be loaded. Check the API server log for details.") from exc


@router.get("/latest")
def latest_candle_analysis(
        symbol: str,
        timeframe: str

) -> str:
    try:
        return get_latest_candle(symbol=symbol, timeframe=timeframe)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Latest candle lookup failed")
        raise HTTPException(status_code=500, detail="The latest candle could not be loaded. Check the API server log for details.") from exc

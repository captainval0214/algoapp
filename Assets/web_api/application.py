from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from Assets.web_api.Controllers.chart import router as chart_router
from Assets.web_api.Controllers.calendar import router as calendar_router
from Assets.web_api.Controllers.candle_analysis import router as candle_analysis_router
from Assets.web_api.Controllers.dashboard import router as dashboard_router
from Assets.web_api.Controllers.jobs import router as jobs_router
from Assets.web_api.Controllers.mitigations import router as mitigations_router
from Assets.web_api.Controllers.interactions import router as interactions_router
from Assets.web_api.Controllers.relationships import router as relationships_router
from Assets.web_api.Controllers.shapes import router as shapes_router
from Assets.web_api.Controllers.visualization import router as visualization_router


def create_api() -> FastAPI:
    api = FastAPI(title="AlgoTrader API")
    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://127.0.0.1:5500",
        ],

        allow_origin_regex=r"^https?://(?:127\.0\.0\.1|localhost)(?::\d+)?$",
        allow_methods=["GET"],
        allow_headers=["Content-Type"],
    )

    api.include_router(chart_router)
    api.include_router(calendar_router)
    api.include_router(candle_analysis_router)
    api.include_router(dashboard_router)
    api.include_router(visualization_router)
    api.include_router(mitigations_router)
    api.include_router(interactions_router)
    api.include_router(relationships_router)
    api.include_router(shapes_router)
    api.include_router(jobs_router)

    @api.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend_dist.is_dir():
        api.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

    return api

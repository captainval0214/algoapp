from fastapi import APIRouter

from Assets.web_api.services.app_gateway import (
    get_saved_shape_module_centers,
    get_shape_module_summary,
)

router = APIRouter(prefix="/api/shapes", tags=["Candle Shapes and Clusters"])


@router.get("/summary")
def shape_summary() -> dict[str, int]:
    return get_shape_module_summary()


@router.get("/centers")
def saved_cluster_centers() -> dict[str, object]:
    return get_saved_shape_module_centers()

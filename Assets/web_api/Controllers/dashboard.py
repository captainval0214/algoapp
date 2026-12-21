from fastapi import APIRouter

from Assets.web_api.services.app_gateway import get_dashboard_data


router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def dashboard() -> dict[str, object]:
    return get_dashboard_data()

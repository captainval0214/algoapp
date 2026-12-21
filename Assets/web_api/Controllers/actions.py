from fastapi import APIRouter

router = APIRouter(prefix="/api/actions", tags=["Actions"])

# Public action routes are intentionally absent. Cluster training and all
# strategy calculations are run from the private service, outside this API.

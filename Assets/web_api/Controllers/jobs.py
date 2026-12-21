from fastapi import APIRouter, HTTPException

from Assets.web_api.services.jobs import get_job


router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.get("/{job_id}")
def job_status(job_id: str) -> dict:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job

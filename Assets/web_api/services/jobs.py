from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Callable
from zoneinfo import ZoneInfo


_NY = ZoneInfo("America/New_York")
_LOGGER = logging.getLogger(__name__)
_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="algo-job")
_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}


def _summarize(result: Any) -> dict[str, Any] | None:
    if result is None:
        return None

    if isinstance(result, dict):
        return result

    if (
        isinstance(result, tuple)
        and len(result) == 2
        and all(isinstance(part, list) for part in result)
    ):
        return {"smts": len(result[0]), "psps": len(result[1])}

    if isinstance(result, (list, tuple)):
        return {"count": len(result)}

    if hasattr(result, "n_clusters"):
        return {"clusters": int(result.n_clusters)}

    return {"completed": True}


def submit_job(
    action: str,
    operation: Callable[..., Any],
    *,
    reports_progress: bool = False,
    total_steps: int = 0,
) -> dict[str, str]:
    job_id = uuid.uuid4().hex

    with _LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "action": action,
            "status": "queued",
            "created_at": datetime.now(_NY).isoformat(),
            "started_at": None,
            "finished_at": None,
            "result": None,
            "error": None,
            "progress": {
                "message": "Queued.",
                "current": 0,
                "total": total_steps,
            },
        }

    def report_progress(message: str, current: int, total: int) -> None:
        with _LOCK:
            job = _JOBS.get(job_id)
            if job is not None:
                job["progress"] = {
                    "message": message,
                    "current": current,
                    "total": total,
                }

    def run() -> None:
        with _LOCK:
            _JOBS[job_id]["status"] = "running"
            _JOBS[job_id]["started_at"] = datetime.now(_NY).isoformat()

        try:
            result = (
                operation(report_progress)
                if reports_progress
                else operation()
            )
        except Exception as exc:
            _LOGGER.exception("Background action failed: %s", action)
            with _LOCK:
                _JOBS[job_id]["status"] = "failed"
                _JOBS[job_id]["error"] = str(exc)
                _JOBS[job_id]["finished_at"] = datetime.now(_NY).isoformat()
                progress_message = _JOBS[job_id]["progress"]["message"]
                _JOBS[job_id]["progress"] = {
                    **_JOBS[job_id]["progress"],
                    "message": (
                        progress_message
                        if progress_message.startswith("Failed:")
                        else "Failed."
                    ),
                }
            return

        with _LOCK:
            _JOBS[job_id]["status"] = "completed"
            _JOBS[job_id]["result"] = _summarize(result)
            _JOBS[job_id]["finished_at"] = datetime.now(_NY).isoformat()
            _JOBS[job_id]["progress"] = {
                **_JOBS[job_id]["progress"],
                "message": "Completed.",
            }

    _EXECUTOR.submit(run)
    return {"job_id": job_id, "status": "queued"}


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return None
        return {**job, "progress": dict(job["progress"])}

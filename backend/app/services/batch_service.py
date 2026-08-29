from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from app.models.schemas import BatchStatus
from app.services.image_service import analyze_image


EXECUTOR = ThreadPoolExecutor(max_workers=2)
BATCHES: dict[str, dict] = {}
LOCK = Lock()


def create_batch(files: list[tuple[str, bytes]], scene_id: str = "default") -> str:
    job_id = str(uuid.uuid4())
    with LOCK:
        BATCHES[job_id] = {"job_id": job_id, "total": len(files), "completed": 0, "failed": 0, "status": "RUNNING", "analysis_ids": [], "errors": []}
    EXECUTOR.submit(_run_batch, job_id, files, scene_id)
    return job_id


def _run_batch(job_id: str, files: list[tuple[str, bytes]], scene_id: str) -> None:
    for filename, data in files:
        try:
            result = analyze_image(data, filename, batch_id=job_id, scene_id=scene_id)
            with LOCK:
                BATCHES[job_id]["analysis_ids"].append(result.analysis_id)
                BATCHES[job_id]["completed"] += 1
        except Exception as exc:
            with LOCK:
                BATCHES[job_id]["failed"] += 1
                BATCHES[job_id]["completed"] += 1
                BATCHES[job_id]["errors"].append({"filename": filename, "error": str(exc)})
    with LOCK:
        BATCHES[job_id]["status"] = "DONE"


def get_batch(job_id: str) -> BatchStatus:
    with LOCK:
        if job_id not in BATCHES:
            raise KeyError(job_id)
        return BatchStatus.model_validate(BATCHES[job_id])

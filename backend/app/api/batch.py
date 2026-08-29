from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.services.batch_service import create_batch, get_batch
from app.services.image_service import get_analysis

router = APIRouter()


@router.post("/batch")
async def batch(files: list[UploadFile] = File(...), scene_id: str = Form("default")):
    payload = [(f.filename or "asset", await f.read()) for f in files]
    job_id = create_batch(payload, scene_id=scene_id)
    return {"job_id": job_id, "total": len(payload), "status": "RUNNING"}


@router.get("/batch/{job_id}")
async def batch_status(job_id: str, include_results: bool = True):
    try:
        status = get_batch(job_id)
        data = status.model_dump()
        if include_results:
            data["results"] = [get_analysis(aid).model_dump() for aid in status.analysis_ids]
        return data
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

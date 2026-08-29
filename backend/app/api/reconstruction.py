from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.reconstruction.device import detect_device
from app.reconstruction.pack_service import (
    asset_path,
    create_pack_batch,
    generate_pack,
    get_pack,
    get_pack_batch,
    pack_batch_zip,
    pack_zip,
)
from app.services.batch_service import get_batch
from app.services.image_service import get_analysis

router = APIRouter()


class PackBatchRequest(BaseModel):
    analysis_ids: list[str] | None = None
    batch_id: str | None = None
    needs: list[str] = ["RECOMMENDED", "STRONGLY_RECOMMENDED"]


@router.get("/reconstruction/device")
async def reconstruction_device():
    return detect_device()


@router.post("/reconstruction/batch")
async def reconstruction_batch(payload: PackBatchRequest):
    try:
        analysis_ids = payload.analysis_ids or []
        if payload.batch_id:
            batch = get_batch(payload.batch_id)
            analysis_ids = batch.analysis_ids
        selected = []
        for aid in analysis_ids:
            result = get_analysis(aid)
            if result.reconstruction_need in payload.needs:
                selected.append(aid)
        job_id = create_pack_batch(selected)
        return {"job_id": job_id, "total": len(selected), "status": "RUNNING"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/reconstruction/batch/{job_id}")
async def reconstruction_batch_status(job_id: str):
    try:
        return get_pack_batch(job_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/reconstruction/batch/{job_id}/zip")
async def reconstruction_batch_zip(job_id: str):
    try:
        path = pack_batch_zip(job_id)
        return FileResponse(path, media_type="application/zip", filename=path.name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/reconstruction/{analysis_id}")
async def reconstruction_detail(analysis_id: str):
    try:
        return get_pack(analysis_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/reconstruction/{analysis_id}")
async def reconstruction_generate(analysis_id: str):
    try:
        return generate_pack(analysis_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/reconstruction/{analysis_id}/asset/{kind}")
async def reconstruction_asset(analysis_id: str, kind: str):
    try:
        media_type = "application/json" if kind == "qc" else "image/png"
        return FileResponse(asset_path(analysis_id, kind), media_type=media_type)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/reconstruction/{analysis_id}/zip")
async def reconstruction_zip(analysis_id: str):
    try:
        path = pack_zip(analysis_id)
        return FileResponse(path, media_type="application/zip", filename=path.name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


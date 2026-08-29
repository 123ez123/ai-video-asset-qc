from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.services.image_service import analyze_image, get_analysis, upload_master, visualization_path

router = APIRouter()


@router.post("/analyze")
async def analyze(file: UploadFile = File(...), scene_id: str = Form("default")):
    try:
        return analyze_image(await file.read(), file.filename or "asset", scene_id=scene_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/master")
async def master(file: UploadFile = File(...), scene_id: str = Form("default")):
    try:
        return upload_master(await file.read(), file.filename or "master", scene_id=scene_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/analysis/{analysis_id}")
async def analysis_detail(analysis_id: str):
    try:
        return get_analysis(analysis_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/analysis/{analysis_id}/visualization/{kind}")
async def analysis_visualization(analysis_id: str, kind: str):
    try:
        return FileResponse(visualization_path(analysis_id, kind), media_type="image/png")
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

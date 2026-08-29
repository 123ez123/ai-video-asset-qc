from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.services.report_service import export_batch

router = APIRouter()


@router.get("/export/{batch_id}")
async def export(batch_id: str, format: str, request: Request):
    try:
        base_url = str(request.base_url).rstrip("/")
        path = export_batch(batch_id, format, base_url)
        media = {"csv": "text/csv", "json": "application/json", "html": "text/html"}[format]
        return FileResponse(path, media_type=media, filename=path.name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

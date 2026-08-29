from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.services.video_depth_service import create_video_depth_job, get_video_depth_job, video_depth_output_path


router = APIRouter()


@router.post("/video-depth")
async def create_video_depth(
    file: UploadFile = File(...),
    target_fps: int = Form(12),
    max_len: int = Form(96),
    max_res: int = Form(768),
):
    try:
        data = await file.read()
        if not data:
            raise ValueError("视频文件为空")
        # 这里做上限保护：视频深度模型比较吃算力，先按“短片段预检”来处理，避免电脑被长视频拖死。
        safe_fps = max(1, min(target_fps, 24))
        safe_len = max(1, min(max_len, 240))
        safe_res = max(256, min(max_res, 1280))
        job_id = create_video_depth_job(data, file.filename or "video.mp4", target_fps=safe_fps, max_len=safe_len, max_res=safe_res)
        return {"job_id": job_id, "status": "RUNNING"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/video-depth/{job_id}")
async def video_depth_status(job_id: str):
    try:
        return get_video_depth_job(job_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/video-depth/{job_id}/download")
async def download_video_depth(job_id: str):
    try:
        return FileResponse(video_depth_output_path(job_id), media_type="video/mp4", filename="depth_video.mp4")
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

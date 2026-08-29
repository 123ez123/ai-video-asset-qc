from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis, batch, export, reconstruction, settings, video_depth
from app.services.storage import ensure_dirs

app = FastAPI(title="AI 视频资产质检", version="0.1.2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analysis.router, prefix="/api", tags=["analysis"])
app.include_router(batch.router, prefix="/api", tags=["batch"])
app.include_router(export.router, prefix="/api", tags=["export"])
app.include_router(reconstruction.router, prefix="/api", tags=["reconstruction"])
app.include_router(settings.router, prefix="/api", tags=["settings"])
app.include_router(video_depth.router, prefix="/api", tags=["video-depth"])


@app.on_event("startup")
async def startup() -> None:
    ensure_dirs()


@app.get("/api/health")
async def health():
    return {"ok": True, "service": "ai-video-asset-qc", "version": "0.1.2"}

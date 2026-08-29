from __future__ import annotations

from fastapi import APIRouter

from app.utils.config import load_config, save_config

router = APIRouter()


@router.get("/settings/qc")
async def get_qc_settings():
    return load_config()


@router.put("/settings/qc")
async def put_qc_settings(config: dict):
    save_config(config)
    return load_config()

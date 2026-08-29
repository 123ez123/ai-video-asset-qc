from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
VIS_DIR = DATA_DIR / "visualizations"
ANALYSIS_DIR = DATA_DIR / "analyses"
MASTER_DIR = DATA_DIR / "masters"
EXPORT_DIR = DATA_DIR / "exports"
RECON_DIR = DATA_DIR / "reconstruction"
MODEL_DIR = DATA_DIR / "models"
VIDEO_DIR = DATA_DIR / "videos"


def ensure_dirs() -> None:
    for d in [UPLOAD_DIR, VIS_DIR, ANALYSIS_DIR, MASTER_DIR, EXPORT_DIR, RECON_DIR, MODEL_DIR, VIDEO_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

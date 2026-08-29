from __future__ import annotations

import os
import time
from pathlib import Path

os.environ.setdefault("QC_FAKE_VIDEO_DEPTH", "1")

import imageio.v2 as imageio
import numpy as np
from fastapi.testclient import TestClient

from app.main import app


def test_video_depth_job_exports_mp4(tmp_path: Path):
    input_path = tmp_path / "input.mp4"
    writer = imageio.get_writer(str(input_path), fps=6, macro_block_size=1, codec="libx264")
    try:
        for i in range(6):
            frame = np.full((64, 96, 3), 80 + i * 18, dtype=np.uint8)
            frame[18:48, 24 + i : 58 + i] = [210, 60, 40]
            writer.append_data(frame)
    finally:
        writer.close()

    client = TestClient(app)
    with input_path.open("rb") as fh:
        created = client.post("/api/video-depth", files={"file": ("测试视频.mp4", fh, "video/mp4")}, data={"target_fps": "6", "max_len": "6", "max_res": "128"})
    assert created.status_code == 200, created.text
    job_id = created.json()["job_id"]
    for _ in range(80):
        status = client.get(f"/api/video-depth/{job_id}").json()
        if status["status"] in {"DONE", "FAILED"}:
            break
        time.sleep(0.05)
    assert status["status"] == "DONE", status
    assert status["meta"]["processed_frames"] == 6
    downloaded = client.get(f"/api/video-depth/{job_id}/download")
    assert downloaded.status_code == 200
    assert downloaded.content[:4] or downloaded.content

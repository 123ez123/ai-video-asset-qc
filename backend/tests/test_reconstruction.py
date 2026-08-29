from __future__ import annotations

import io
import os
import time
import zipfile

os.environ.setdefault("QC_DISABLE_AI_DEPTH", "1")

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.models.schemas import MetricResult
from app.reconstruction import clay, depth, flat, line
from app.reconstruction.scorer import reconstruction_need
from app.utils.config import load_config


CFG = load_config()


def image_bytes(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr.astype(np.uint8)).save(buf, format="PNG")
    return buf.getvalue()


def clean_image(size: int = 128) -> np.ndarray:
    arr = np.full((size, size, 3), 128, dtype=np.uint8)
    cv2.circle(arr, (size // 2, size // 2), size // 4, (210, 80, 90), -1, cv2.LINE_AA)
    return arr


def dirty_image(size: int = 160) -> np.ndarray:
    rng = np.random.default_rng(12)
    arr = clean_image(size).astype(np.float32)
    arr += rng.normal(0, 32, arr.shape)
    arr[:, ::2] += 45
    blur = cv2.GaussianBlur(np.clip(arr, 0, 255).astype(np.uint8), (0, 0), 1.0)
    return cv2.addWeighted(np.clip(arr, 0, 255).astype(np.uint8), 2.4, blur, -1.4, 0)


def test_reconstruction_generators_return_images():
    img = dirty_image()
    flat_img = flat.generate(img)
    line_img = line.generate(img)
    depth_img = depth.generate(img)
    clay_img = clay.generate(depth_img)
    for out in [flat_img, line_img, depth_img, clay_img]:
        assert out.shape == img.shape
        assert out.dtype == np.uint8
    assert np.std(line_img) > 0


def test_reconstruction_need_rules():
    tone_only = [
        MetricResult(key="flat_noise", label="", raw=0, score=95, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="high_frequency", label="", raw=0, score=95, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="edge_halo", label="", raw=0, score=95, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="temporal", label="", raw=0, score=95, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="white_balance", label="", raw=0, score=40, status="FAIL", explanation="", evidence="", recommendation=""),
    ]
    assert reconstruction_need(tone_only, CFG)[0] == "NONE"
    severe = [m.model_copy(update={"score": 20, "status": "FAIL"}) for m in tone_only[:4]]
    assert reconstruction_need(severe, CFG)[0] == "STRONGLY_RECOMMENDED"


def test_pack_service_cache_and_zip():
    client = TestClient(app)
    first = client.post("/api/analyze", files={"file": ("dirty.png", image_bytes(dirty_image()), "image/png")})
    assert first.status_code == 200, first.text
    analysis = first.json()
    assert analysis["reconstruction_need"] != "NONE"
    generated = client.post(f"/api/reconstruction/{analysis['analysis_id']}")
    assert generated.status_code == 200, generated.text
    pack = generated.json()
    assert pack["status"] == "COMPLETED"
    assert set(pack["outputs"]) == {"flat", "line_clean", "depth", "clay"}
    again = client.post(f"/api/reconstruction/{analysis['analysis_id']}").json()
    assert again["cache_key"] == pack["cache_key"]
    zip_res = client.get(f"/api/reconstruction/{analysis['analysis_id']}/zip")
    assert zip_res.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(zip_res.content))
    names = "\n".join(zf.namelist())
    assert "flat.png" in names and "line_clean.png" in names and "qc.json" in names


def test_pack_batch_generates_and_exports_zip():
    client = TestClient(app)
    files = [("files", (f"dirty_{i}.png", image_bytes(dirty_image(96 + i)), "image/png")) for i in range(3)]
    batch = client.post("/api/batch", files=files).json()
    for _ in range(80):
        status = client.get(f"/api/batch/{batch['job_id']}").json()
        if status["status"] == "DONE":
            break
        time.sleep(0.05)
    assert len(status["results"]) == 3
    pack_batch = client.post("/api/reconstruction/batch", json={"batch_id": batch["job_id"], "needs": ["OPTIONAL", "RECOMMENDED", "STRONGLY_RECOMMENDED"]}).json()
    for _ in range(80):
        pack_status = client.get(f"/api/reconstruction/batch/{pack_batch['job_id']}").json()
        if pack_status["status"] == "DONE":
            break
        time.sleep(0.05)
    assert pack_status["completed"] == pack_batch["total"]
    zip_res = client.get(f"/api/reconstruction/batch/{pack_batch['job_id']}/zip")
    assert zip_res.status_code == 200
    assert b"summary.csv" in zip_res.content

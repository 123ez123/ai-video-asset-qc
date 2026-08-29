from __future__ import annotations

import io
import time

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


def png_bytes(name_value: int = 128) -> bytes:
    arr = np.full((96, 96, 3), name_value, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def test_analyze_chinese_filename_and_cache():
    client = TestClient(app)
    data = png_bytes()
    files = {"file": ("角色A_V12.png", data, "image/png")}
    first = client.post("/api/analyze", files=files)
    assert first.status_code == 200, first.text
    second = client.post("/api/analyze", files=files)
    assert second.status_code == 200, second.text
    body = second.json()
    assert body["original_filename"] == "角色A_V12.png"
    assert body["engine_version"] == "0.1.2"
    assert body["cache_hit"] is True


def test_master_batch_and_exports():
    client = TestClient(app)
    master = client.post("/api/master", files={"file": ("master.png", png_bytes(120), "image/png")})
    assert master.status_code == 200
    files = [
        ("files", ("A.png", png_bytes(100), "image/png")),
        ("files", ("B.png", png_bytes(220), "image/png")),
    ]
    created = client.post("/api/batch", files=files)
    assert created.status_code == 200, created.text
    job = created.json()["job_id"]
    for _ in range(80):
        status = client.get(f"/api/batch/{job}").json()
        if status["status"] == "DONE":
            break
        time.sleep(0.05)
    assert status["completed"] == 2
    for fmt in ["csv", "json", "html"]:
        res = client.get(f"/api/export/{job}?format={fmt}")
        assert res.status_code == 200, res.text

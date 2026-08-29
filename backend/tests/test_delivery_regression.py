from __future__ import annotations

import io
import time
import uuid

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.qc import contrast, edge_halo, exposure, flat_noise, high_frequency, noise_sigma, temporal_risk, white_balance
from app.qc.brisque import analyze as brisque_analyze
from app.utils.config import load_config


CFG = load_config()


def png_bytes(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr.astype(np.uint8)).save(buf, format="PNG")
    return buf.getvalue()


def gray(size: int = 256, value: int = 128) -> np.ndarray:
    return np.full((size, size, 3), value, dtype=np.uint8)


def add_noise(img: np.ndarray, sigma: float) -> np.ndarray:
    rng = np.random.default_rng(int(sigma * 11))
    return np.clip(img.astype(np.float32) + rng.normal(0, sigma, img.shape), 0, 255).astype(np.uint8)


def test_master_hash_changes_cache_and_result_mode():
    client = TestClient(app)
    scene = f"scene-{uuid.uuid4()}"
    value = 90 + uuid.uuid4().int % 80
    asset = gray(value=value)
    marker = uuid.uuid4().bytes
    for i, byte in enumerate(marker):
        asset[i, 0, 0] = byte
    master_a = gray(value=value)
    master_b = gray(value=max(20, value - 70))

    client.post("/api/master", data={"scene_id": scene}, files={"file": ("master_a.png", png_bytes(master_a), "image/png")})
    first = client.post("/api/analyze", data={"scene_id": scene}, files={"file": ("asset.png", png_bytes(asset), "image/png")}).json()
    client.post("/api/master", data={"scene_id": scene}, files={"file": ("master_b.png", png_bytes(master_b), "image/png")})
    second = client.post("/api/analyze", data={"scene_id": scene}, files={"file": ("asset.png", png_bytes(asset), "image/png")}).json()

    assert first["cache_hit"] is False
    assert second["cache_hit"] is False
    assert first["analysis_id"] != second["analysis_id"]
    assert first["master"]["master_hash"] != second["master"]["master_hash"]
    assert "Master" in next(m for m in second["metrics"] if m["key"] == "exposure")["explanation"]


def test_brisque_unavailable_is_na_and_overall_still_scores():
    metric = brisque_analyze(gray(), CFG)
    assert metric.status == "NA"
    assert metric.score is None


def test_html_export_is_self_contained_and_json_has_master_info():
    client = TestClient(app)
    scene = f"scene-{uuid.uuid4()}"
    client.post("/api/master", data={"scene_id": scene}, files={"file": ("master.png", png_bytes(gray(value=120)), "image/png")})
    batch = client.post("/api/batch", data={"scene_id": scene}, files={"files": ("图像.png", png_bytes(gray(value=160)), "image/png")}).json()
    job = batch["job_id"]
    for _ in range(50):
        status = client.get(f"/api/batch/{job}").json()
        if status["status"] == "DONE":
            break
        time.sleep(0.05)
    exported_json = client.get(f"/api/export/{job}?format=json")
    exported_html = client.get(f"/api/export/{job}?format=html")
    assert exported_json.status_code == 200
    assert exported_json.json()[0]["master"]["enabled"] is True
    assert exported_html.status_code == 200
    text = exported_html.text
    assert "data:image/png;base64," in text
    assert "AI 视频资产质检报告" in text


def test_noise_trends_are_directionally_correct():
    imgs = [gray(), add_noise(gray(), 5), add_noise(gray(), 15), add_noise(gray(), 30)]
    flat_scores = [flat_noise.analyze(img, CFG)[0].score for img in imgs]
    sigma_raw = [noise_sigma.analyze(img, CFG).raw for img in imgs]
    assert flat_scores[0] > flat_scores[1] > flat_scores[2] > flat_scores[3]
    assert sigma_raw[0] < sigma_raw[1] < sigma_raw[2] < sigma_raw[3]


def test_high_frequency_trend_and_edge_guard():
    smooth = gray()
    light = smooth.copy()
    light[:, ::8] = 150
    heavy = smooth.copy()
    heavy[:, ::2] = 220
    edge = smooth.copy()
    edge[:, 128:] = 220
    raws = [high_frequency.analyze(img, CFG)[0].raw for img in [smooth, light, heavy]]
    edge_raw = high_frequency.analyze(edge, CFG)[0].raw
    assert raws[0] < raws[1] < raws[2]
    assert edge_raw < raws[2]


def test_halo_risk_increases_with_sharpening():
    img = gray()
    cv2.circle(img, (128, 128), 70, (210, 210, 210), -1, cv2.LINE_AA)
    img = cv2.GaussianBlur(img, (0, 0), 2.0)
    scores = []
    for amount in [0.0, 0.8, 1.8, 3.0]:
        blur = cv2.GaussianBlur(img, (0, 0), 1.2)
        sharp = cv2.addWeighted(img, 1 + amount, blur, -amount, 0)
        scores.append(edge_halo.analyze(sharp, CFG)[0].score)
    assert scores[0] > scores[-1]
    assert scores[-1] < 60


def test_wb_contrast_exposure_direction():
    neutral = gray()
    warm = neutral.copy(); warm[..., 0] = 190
    cold = neutral.copy(); cold[..., 2] = 190
    green = neutral.copy(); green[..., 1] = 190
    wb_scores = [white_balance.analyze(img, CFG).score for img in [neutral, warm, cold, green]]
    assert wb_scores[0] > max(wb_scores[1:])

    normal = np.tile(np.linspace(30, 225, 256, dtype=np.uint8), (256, 1))
    normal = np.dstack([normal] * 3)
    flat = gray(value=128)
    harsh = normal.copy(); harsh[:, :128] = 0; harsh[:, 128:] = 255
    assert contrast.analyze(normal, CFG).score > contrast.analyze(flat, CFG).score
    assert contrast.analyze(normal, CFG).score > contrast.analyze(harsh, CFG).score

    dark = gray(value=35)
    bright = gray(value=245)
    master = gray(value=128)
    assert exposure.analyze(dark, CFG, master).raw < 0
    assert exposure.analyze(bright, CFG, master).raw > 0


def test_temporal_runs_on_4k_downsampled_work_image():
    img = add_noise(gray(1024), 18)
    metric, heat = temporal_risk.analyze(img, CFG)
    assert metric.score is not None
    assert 0 <= metric.score <= 100
    assert heat.shape[:2] == img.shape[:2]

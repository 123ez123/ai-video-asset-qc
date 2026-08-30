from __future__ import annotations

import cv2
import numpy as np

from app.qc import contrast, edge_halo, exposure, flat_noise, high_frequency, noise_sigma, scorer, white_balance
from app.models.schemas import MetricResult
from app.utils.config import load_config


CFG = load_config()


def gray(size: int = 256, value: int = 128) -> np.ndarray:
    return np.full((size, size, 3), value, dtype=np.uint8)


def noisy(img: np.ndarray, sigma: float = 24) -> np.ndarray:
    rng = np.random.default_rng(7)
    noise = rng.normal(0, sigma, img.shape)
    return np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def test_flat_noise_drops_on_gaussian_noise():
    clean, _ = flat_noise.analyze(gray(), CFG)
    dirty, _ = flat_noise.analyze(noisy(gray()), CFG)
    assert clean.score is not None and dirty.score is not None
    assert clean.score > dirty.score + 20


def test_noise_sigma_drops_on_noise():
    clean = noise_sigma.analyze(gray(), CFG)
    dirty = noise_sigma.analyze(noisy(gray()), CFG)
    assert clean.score is not None and dirty.score is not None
    assert clean.score > dirty.score


def test_high_frequency_detects_checker_texture():
    clean, _ = high_frequency.analyze(gray(), CFG)
    checker = np.indices((256, 256)).sum(axis=0) % 2
    img = np.dstack([checker * 255] * 3).astype(np.uint8)
    dirty, _ = high_frequency.analyze(img, CFG)
    assert clean.score is not None and dirty.score is not None
    assert clean.score > dirty.score


def test_halo_score_drops_after_sharpening():
    img = gray()
    img[:, 128:] = 210
    img = cv2.GaussianBlur(img, (0, 0), 1.6)
    clean, _ = edge_halo.analyze(img, CFG)
    blur = cv2.GaussianBlur(img, (0, 0), 1.3)
    sharp = cv2.addWeighted(img, 3.0, blur, -2.0, 0)
    halo, _ = edge_halo.analyze(sharp, CFG)
    assert clean.score is not None and halo.score is not None
    assert clean.score >= halo.score


def test_white_balance_detects_cold_bias():
    neutral = gray()
    cold = neutral.copy()
    cold[..., 2] = 190
    wb = white_balance.analyze(cold, CFG)
    assert wb.raw is not None
    assert wb.score is not None and wb.score < 90


def test_contrast_detects_flat_image_against_master():
    master = np.zeros((256, 256, 3), dtype=np.uint8)
    master[:, 128:] = 255
    flat = gray(value=130)
    c = contrast.analyze(flat, CFG, master)
    assert c.raw is not None and c.raw < 0
    assert c.score is not None and c.score < 80


def test_exposure_detects_overexposure_against_master():
    master = gray(value=120)
    bright = gray(value=220)
    e = exposure.analyze(bright, CFG, master)
    assert e.raw is not None and e.raw > 0
    assert e.score is not None and e.score < 85


def test_scorer_weighted_status_and_categories():
    metrics = [
        MetricResult(key="flat_noise", label="Flat", raw=0, score=90, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="edge_halo", label="Halo", raw=0, score=90, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="white_balance", label="WB", raw=0, score=90, status="PASS", explanation="", evidence="", recommendation=""),
    ]
    overall = scorer.weighted_overall(metrics, CFG)
    status, risks = scorer.apply_status(overall, metrics, CFG)
    assert overall == 90
    assert status == "PASS"
    assert risks == []


def test_clean_render_halo_is_review_not_fail():
    metrics = [
        MetricResult(key="flat_noise", label="平坦区域噪声", raw=0, score=88, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="noise_sigma", label="整体噪声强度", raw=0, score=96, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="high_frequency", label="高频碎纹理", raw=0, score=37, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="edge_halo", label="边缘光晕 / 过锐", raw=0, score=0, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="white_balance", label="白平衡偏差", raw=0, score=47, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="contrast", label="对比度 / 光比", raw=0, score=99, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="exposure", label="曝光", raw=0, score=99, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="temporal", label="视频闪烁风险", raw=0, score=65, status="FAIL", explanation="", evidence="", recommendation=""),
    ]
    status, risks = scorer.apply_status(63.6, metrics, CFG)
    assert status == "REVIEW"
    assert risks and risks[0].severity == "MEDIUM"


def test_dirty_image_still_fails_hard_rules():
    metrics = [
        MetricResult(key="flat_noise", label="平坦区域噪声", raw=0, score=20, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="noise_sigma", label="整体噪声强度", raw=0, score=35, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="high_frequency", label="高频碎纹理", raw=0, score=20, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="edge_halo", label="边缘光晕 / 过锐", raw=0, score=0, status="FAIL", explanation="", evidence="", recommendation=""),
        MetricResult(key="contrast", label="对比度 / 光比", raw=0, score=90, status="PASS", explanation="", evidence="", recommendation=""),
        MetricResult(key="exposure", label="曝光", raw=0, score=90, status="PASS", explanation="", evidence="", recommendation=""),
    ]
    status, risks = scorer.apply_status(35, metrics, CFG)
    assert status == "FAIL"
    assert any(r.severity == "HIGH" for r in risks)

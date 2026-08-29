from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import badness_to_score, score_status
from app.utils.image_utils import heatmap_rgb, luminance


def analyze(rgb: np.ndarray, cfg: dict) -> tuple[MetricResult, np.ndarray]:
    y = luminance(rgb, linear=True)
    sobel = cv2.magnitude(cv2.Sobel(y, cv2.CV_32F, 1, 0), cv2.Sobel(y, cv2.CV_32F, 0, 1))
    strong_edges = sobel > np.percentile(sobel, 88)
    band = cv2.dilate(strong_edges.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    high = np.abs(y - cv2.GaussianBlur(y, (0, 0), 1.0))
    lap = np.abs(cv2.Laplacian(y, cv2.CV_32F, ksize=3))
    if np.any(band):
        # 过锐化通常表现为边缘附近少量强振铃，所以用高分位数比均值更敏感。
        raw_signal = float(np.percentile(lap[band], 95) + np.mean(high[band]) * 0.5)
        raw = max(0.0, raw_signal - 0.08)
    else:
        raw = 0.0
    score = badness_to_score(raw, cfg["normalization"]["edge_halo_bad"], 0.8)
    heat = (lap + high) * band.astype(np.float32)
    return MetricResult(
        key="edge_halo",
        label="边缘光晕 / 过锐",
        raw=raw,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation="强边缘附近出现亮边、黑边或 ringing 时，视频运动中轮廓容易闪烁。",
        evidence=f"边缘邻域光晕强度：{raw:.4f}",
        recommendation="疑似过度锐化或超分，建议降低锐化/清晰度，避免再次 AI 增强。",
        visualization="edge_halo",
    ), heatmap_rgb(heat)

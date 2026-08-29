from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import badness_to_score, score_status
from app.utils.image_utils import heatmap_rgb, luminance


def analyze(rgb: np.ndarray, cfg: dict) -> tuple[MetricResult, np.ndarray]:
    y = luminance(rgb, linear=True)
    gx = cv2.Sobel(y, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(y, cv2.CV_32F, 0, 1, ksize=3)
    grad = cv2.magnitude(gx, gy)
    threshold = max(0.01, float(np.percentile(grad, 45)))
    flat_mask = grad < threshold
    blur = cv2.GaussianBlur(y, (0, 0), 1.4)
    residual = np.abs(y - blur)
    if flat_mask.mean() < 0.08:
        flat_mask = grad < float(np.percentile(grad, 60))
    raw = float(np.mean(residual[flat_mask])) if np.any(flat_mask) else float(np.mean(residual))
    score = badness_to_score(raw, cfg["normalization"]["flat_noise_bad"], 0.85)
    heat = residual * flat_mask.astype(np.float32)
    return MetricResult(
        key="flat_noise",
        label="平坦区域噪声",
        raw=raw,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation="平坦区域检测到的细碎残差越高，进入视频模型后越容易出现纹理游动或闪烁。",
        evidence=f"平坦区域残差均值：{raw:.4f}；平坦区域占比：{flat_mask.mean()*100:.1f}%",
        recommendation="如果该项偏低，优先回到更干净的母版，避免继续锐化或 AI 增强。",
        visualization="flat_noise",
    ), heatmap_rgb(heat)

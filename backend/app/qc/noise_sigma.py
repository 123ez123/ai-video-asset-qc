from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import badness_to_score, score_status
from app.utils.image_utils import luminance


def analyze(rgb: np.ndarray, cfg: dict) -> MetricResult:
    y = luminance(rgb, linear=True)
    med = cv2.medianBlur((y * 255).astype(np.uint8), 3).astype(np.float32) / 255.0
    # 用 robust MAD 估计整体噪声；这是 skimage estimate_sigma 不可用时的本地稳定替代。
    residual = y - med
    sigma = float(np.median(np.abs(residual - np.median(residual))) * 1.4826)
    score = badness_to_score(sigma, cfg["normalization"]["noise_sigma_bad"], 0.9)
    return MetricResult(
        key="noise_sigma",
        label="整体噪声强度",
        raw=sigma,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation="估计整张图的随机噪声强度，噪声过高会放大视频帧间不稳定。",
        evidence=f"亮度噪声估计值：{sigma:.4f}",
        recommendation="噪声高时不要继续生成式二次修图，建议使用干净源图重新输出。",
    )

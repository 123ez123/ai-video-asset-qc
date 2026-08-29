from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import badness_to_score, score_status
from app.utils.image_utils import srgb_to_float


def _neutral_stats(rgb: np.ndarray) -> tuple[float, float, float]:
    rgb01 = srgb_to_float(rgb)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    sat = hsv[..., 1] / 255.0
    val = hsv[..., 2] / 255.0
    mask = (sat < 0.22) & (val > 0.18) & (val < 0.88)
    if mask.mean() < 0.02:
        mask = (val > 0.12) & (val < 0.92)
    sample = rgb01[mask] if np.any(mask) else rgb01.reshape(-1, 3)
    mean = sample.mean(axis=0)
    total = float(mean.sum() + 1e-6)
    r, g, b = [float(x / total) for x in mean]
    warm_cool = (r - b) / max(r + b, 1e-6)
    green_magenta = g - (r + b) / 2.0
    return warm_cool, green_magenta, float(mask.mean())


def analyze(rgb: np.ndarray, cfg: dict, master_rgb: np.ndarray | None = None) -> MetricResult:
    warm, tint, coverage = _neutral_stats(rgb)
    if master_rgb is not None:
        mwarm, mtint, _ = _neutral_stats(master_rgb)
        delta = float(abs(warm - mwarm) + abs(tint - mtint))
        score = badness_to_score(delta, cfg["normalization"]["white_balance_bad_delta"], 0.85)
        evidence = f"相对 Master 白平衡偏差：{delta:.4f}；冷暖偏差：{(warm-mwarm)*100:+.1f}%；绿/洋红偏差：{(tint-mtint)*100:+.1f}%"
        explanation = "已使用 Scene Master 对比白平衡，偏差越大，同一场景进入视频后越容易出现镜头间色彩跳变。"
    else:
        delta = float(abs(warm) + abs(tint))
        score = badness_to_score(delta, cfg["normalization"]["white_balance_bad_delta"], 0.85)
        evidence = f"冷暖倾向：{warm*100:+.1f}%；绿/洋红倾向：{tint*100:+.1f}%；可用中性区域：{coverage*100:.1f}%"
        explanation = "未提供 Master 时，系统从低饱和、中等曝光区域估计白平衡偏移。"
    return MetricResult(
        key="white_balance",
        label="白平衡偏差",
        raw=delta,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation=explanation,
        evidence=evidence,
        recommendation="白平衡失败时，优先做确定性色彩校正，通常不需要重新生成图片。",
    )

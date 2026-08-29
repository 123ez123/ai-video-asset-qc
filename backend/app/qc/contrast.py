from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import clamp_score, score_status
from app.utils.image_utils import luminance


def _contrast_stats(rgb: np.ndarray) -> dict[str, float]:
    y = luminance(rgb, linear=True)
    p = np.percentile(y, [1, 5, 50, 95, 99])
    rms = float(np.std(y))
    local = float(np.mean(np.abs(y - cv2.GaussianBlur(y, (0, 0), 5.0))))
    return {"p1": float(p[0]), "p5": float(p[1]), "p50": float(p[2]), "p95": float(p[3]), "p99": float(p[4]), "rms": rms, "local": local}


def analyze(rgb: np.ndarray, cfg: dict, master_rgb: np.ndarray | None = None) -> MetricResult:
    stats = _contrast_stats(rgb)
    if master_rgb is not None:
        m = _contrast_stats(master_rgb)
        delta = (stats["rms"] - m["rms"]) / max(m["rms"], 1e-6)
        raw = float(delta)
        score = clamp_score(100 - abs(delta) * 180)
        evidence = f"相对 Master 对比度偏差：{delta*100:+.1f}%；当前 RMS：{stats['rms']:.3f}；Master RMS：{m['rms']:.3f}"
        explanation = "已使用 Scene Master 对比对比度和光比，偏差过大会造成同场景资产不统一。"
    else:
        low = cfg["normalization"]["contrast_low"]
        high = cfg["normalization"]["contrast_high"]
        rms = stats["rms"]
        raw = rms
        if rms < low:
            score = clamp_score(100 * rms / low)
        elif rms > high:
            score = clamp_score(100 * (1 - min(1, (rms - high) / high)))
        else:
            target = cfg["normalization"]["contrast_target_rms"]
            score = clamp_score(100 - abs(rms - target) * 120)
        evidence = f"亮度 P5/P50/P95：{stats['p5']:.3f}/{stats['p50']:.3f}/{stats['p95']:.3f}；整体对比度：{rms:.3f}；局部对比度：{stats['local']:.3f}"
        explanation = "检测画面是否过平或过硬。AI 视频参考图更需要受控光比，而不是一味高对比。"
    return MetricResult(
        key="contrast",
        label="对比度 / 光比",
        raw=raw,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation=explanation,
        evidence=evidence,
        recommendation="如果对比度失败但噪声良好，建议用曲线或 Lift-Gamma-Gain 修正，不要做生成式二次修图。",
    )

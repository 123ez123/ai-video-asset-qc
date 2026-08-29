from __future__ import annotations

import math

import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import clamp_score, score_status
from app.utils.image_utils import luminance


def _stats(rgb) -> dict[str, float]:
    y = luminance(rgb, linear=True)
    p = np.percentile(y, [5, 50, 95])
    return {
        "p5": float(p[0]),
        "p50": float(p[1]),
        "p95": float(p[2]),
        "mean": float(np.mean(y)),
        "shadow_clip": float(np.mean(y < 0.01) * 100),
        "highlight_clip": float(np.mean(y > 0.99) * 100),
    }


def analyze(rgb: np.ndarray, cfg: dict, master_rgb: np.ndarray | None = None) -> MetricResult:
    s = _stats(rgb)
    clip = max(s["shadow_clip"], s["highlight_clip"])
    if master_rgb is not None:
        m = _stats(master_rgb)
        ev = math.log2(max(s["mean"], 1e-5) / max(m["mean"], 1e-5))
        raw = float(ev)
        score = clamp_score(100 - abs(ev) * 55 - clip * 4)
        evidence = f"相对 Master 曝光偏差：{ev:+.2f} EV；高光裁切：{s['highlight_clip']:.2f}%；暗部裁切：{s['shadow_clip']:.2f}%"
        explanation = "已使用 Scene Master 估算曝光 EV 偏差。偏差大时，视频镜头衔接会出现明暗跳变。"
    else:
        p50 = s["p50"]
        raw = p50
        dark = cfg["normalization"]["exposure_dark_p50"]
        bright = cfg["normalization"]["exposure_bright_p50"]
        if p50 < dark:
            score = clamp_score(100 * p50 / dark)
        elif p50 > bright:
            score = clamp_score(100 * (1 - (p50 - bright) / (1 - bright)))
        else:
            score = clamp_score(100 - clip * 5)
        evidence = f"亮度 P5/P50/P95：{s['p5']:.3f}/{s['p50']:.3f}/{s['p95']:.3f}；高光裁切：{s['highlight_clip']:.2f}%；暗部裁切：{s['shadow_clip']:.2f}%"
        explanation = "检测欠曝、过曝和裁切风险，暗部彩噪和高光死白都会降低视频稳定性。"
    return MetricResult(
        key="exposure",
        label="曝光",
        raw=raw,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation=explanation,
        evidence=evidence,
        recommendation="曝光偏差优先用确定性调色工具修正；严重 clipping 时建议重出源图。",
    )

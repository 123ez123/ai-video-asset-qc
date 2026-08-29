from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import badness_to_score, score_status
from app.utils.image_utils import heatmap_rgb, luminance


def analyze(rgb: np.ndarray, cfg: dict) -> tuple[MetricResult, np.ndarray]:
    y = luminance(rgb, linear=True)
    lap = np.abs(cv2.Laplacian(y, cv2.CV_32F, ksize=3))
    highpass = np.abs(y - cv2.GaussianBlur(y, (0, 0), 0.8))
    sobel = cv2.magnitude(cv2.Sobel(y, cv2.CV_32F, 1, 0), cv2.Sobel(y, cv2.CV_32F, 0, 1))
    edge_mask = sobel > np.percentile(sobel, 82)
    non_edge = ~cv2.dilate(edge_mask.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    # 如果整张图都是碎纹理，edge mask 可能覆盖过多；这时不能把污染全部排除。
    signal = 0.65 * lap + 0.35 * highpass
    if non_edge.mean() < 0.18:
        non_edge = np.ones_like(non_edge, dtype=bool)
    hf_energy = float(np.mean(signal[non_edge])) if np.any(non_edge) else float(np.mean(signal))
    total_energy = float(np.mean(np.abs(y - np.mean(y))) + 1e-6)
    raw = hf_energy / (total_energy + 1e-6)
    score = badness_to_score(raw, cfg["normalization"]["high_frequency_bad"], 0.75)
    heat = signal * non_edge.astype(np.float32)
    return MetricResult(
        key="high_frequency",
        label="高频碎纹理",
        raw=raw,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation="非结构边缘区域的高频纹理越密，越可能来自假毛孔、碎发、布料假纹理或多代 AI 编辑污染。",
        evidence=f"非结构边缘区域高频密度：{raw:.4f}",
        recommendation="高频污染高时，不建议再做锐化、清晰度或 AI 超分处理。",
        visualization="high_frequency",
    ), heatmap_rgb(heat)

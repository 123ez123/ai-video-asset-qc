from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult
from app.qc.common import badness_to_score, score_status
from app.utils.image_utils import heatmap_rgb, luminance


def _warp(rgb: np.ndarray, angle: float = 0, scale: float = 1, tx: float = 0, ty: float = 0) -> np.ndarray:
    h, w = rgb.shape[:2]
    mat = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
    mat[:, 2] += [tx, ty]
    return cv2.warpAffine(rgb, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)


def analyze(rgb: np.ndarray, cfg: dict) -> tuple[MetricResult, np.ndarray]:
    base_y = luminance(rgb, linear=True)
    base_hf = base_y - cv2.GaussianBlur(base_y, (0, 0), 1.0)
    variants = [
        _warp(rgb, tx=0.5),
        _warp(rgb, tx=1.0),
        _warp(rgb, scale=1.0015),
        _warp(rgb, scale=1.003),
        _warp(rgb, angle=0.1),
        _warp(rgb, angle=-0.1),
    ]
    diffs = []
    for frame in variants:
        y = luminance(frame, linear=True)
        hf = y - cv2.GaussianBlur(y, (0, 0), 1.0)
        diffs.append(np.abs(hf - base_hf))
    diff = np.mean(np.stack(diffs, axis=0), axis=0)
    raw = float(np.mean(diff))
    score = badness_to_score(raw, cfg["normalization"]["temporal_bad"], 0.8)
    return MetricResult(
        key="temporal",
        label="视频闪烁风险",
        raw=raw,
        score=score,
        status=score_status(score, cfg["thresholds"]["metric_pass"], cfg["thresholds"]["metric_warning"]),
        explanation="实验指标：用亚像素移动、微缩放和微旋转模拟视频运动，估计高频纹理帧间不稳定风险。",
        evidence=f"微运动后的高频变化均值：{raw:.4f}",
        recommendation="视频闪烁风险偏高通常意味着纹理太碎或边缘太硬，建议降低细节强度后再进入视频模型。",
        visualization="temporal",
    ), heatmap_rgb(diff)

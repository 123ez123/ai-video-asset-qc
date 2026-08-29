from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    denoised = cv2.bilateralFilter(rgb, d=9, sigmaColor=58, sigmaSpace=11)
    smooth = cv2.pyrMeanShiftFiltering(denoised, sp=12, sr=24)
    # 轻量色彩量化：减少碎色，但保留主要配色和大明暗。
    lab = cv2.cvtColor(smooth, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)
    a = (np.round(a.astype(np.float32) / 6) * 6).clip(0, 255).astype(np.uint8)
    b = (np.round(b.astype(np.float32) / 6) * 6).clip(0, 255).astype(np.uint8)
    merged = cv2.merge([l, a, b])
    return cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)

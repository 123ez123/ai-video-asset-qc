from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    smooth = _edge_preserve(rgb)
    smooth = cv2.bilateralFilter(smooth, d=7, sigmaColor=54, sigmaSpace=11)
    smooth = cv2.pyrMeanShiftFiltering(smooth, sp=10, sr=18)
    lab = cv2.cvtColor(smooth, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)

    l = cv2.bilateralFilter(l, d=7, sigmaColor=34, sigmaSpace=12)
    l = (np.round(l.astype(np.float32) / 6) * 6).clip(0, 255).astype(np.uint8)
    a = (np.round(a.astype(np.float32) / 5) * 5).clip(0, 255).astype(np.uint8)
    b = (np.round(b.astype(np.float32) / 5) * 5).clip(0, 255).astype(np.uint8)
    poster = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2RGB)

    # 平涂图目标是保留大色块和主体边界，同时压掉细碎纹理、压缩噪点、伪细节。
    return cv2.addWeighted(smooth, 0.62, poster, 0.38, 0)


def _edge_preserve(rgb: np.ndarray) -> np.ndarray:
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    try:
        out = cv2.edgePreservingFilter(bgr, flags=1, sigma_s=46, sigma_r=0.24)
    except Exception:
        out = cv2.bilateralFilter(bgr, d=13, sigmaColor=85, sigmaSpace=24)
    return cv2.cvtColor(out, cv2.COLOR_BGR2RGB)

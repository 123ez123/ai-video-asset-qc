from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    blur = cv2.GaussianBlur(gray, (0, 0), 7.0)
    edges = cv2.Laplacian(cv2.GaussianBlur(gray, (0, 0), 1.4), cv2.CV_32F)
    proxy = 0.72 * blur + 0.28 * (1.0 - np.abs(edges))
    proxy = cv2.GaussianBlur(proxy, (0, 0), 5.0)
    lo, hi = np.percentile(proxy, [2, 98])
    if hi <= lo:
        out = np.full_like(proxy, 0.5)
    else:
        out = np.clip((proxy - lo) / (hi - lo), 0, 1)
    g = (out * 255).astype(np.uint8)
    return np.dstack([g, g, g])

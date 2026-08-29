from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l = lab[..., 0].astype(np.float32) / 255.0
    sat = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32) / 255.0
    y = np.linspace(1.0, 0.0, rgb.shape[0], dtype=np.float32)[:, None]
    base = 0.62 * cv2.GaussianBlur(l, (0, 0), 9.0) + 0.23 * y + 0.15 * cv2.GaussianBlur(sat, (0, 0), 5.0)
    edges = np.abs(cv2.Laplacian(cv2.GaussianBlur(l, (0, 0), 1.2), cv2.CV_32F))
    proxy = cv2.GaussianBlur(base - 0.12 * edges, (0, 0), 4.5)
    lo, hi = np.percentile(proxy, [1, 99])
    if hi <= lo:
        out = np.full_like(proxy, 0.5)
    else:
        out = np.clip((proxy - lo) / (hi - lo), 0, 1)
    g = (out * 255).astype(np.uint8)
    return np.dstack([g, g, g])

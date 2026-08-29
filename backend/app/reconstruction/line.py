from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(cv2.bilateralFilter(rgb, 7, 45, 9), cv2.COLOR_RGB2GRAY)
    gray = cv2.GaussianBlur(gray, (0, 0), 1.1)
    edges = cv2.Canny(gray, 42, 118)
    # 删除小碎边缘，保留轮廓和大结构线。
    num, labels, stats, _ = cv2.connectedComponentsWithStats(edges, 8)
    cleaned = np.zeros_like(edges)
    min_area = max(10, int(edges.size * 0.000035))
    for idx in range(1, num):
        if stats[idx, cv2.CC_STAT_AREA] >= min_area:
            cleaned[labels == idx] = 255
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
    line = 255 - cleaned
    return np.dstack([line, line, line])

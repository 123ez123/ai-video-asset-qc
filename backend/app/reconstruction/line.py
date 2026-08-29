from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    filtered = cv2.bilateralFilter(rgb, d=13, sigmaColor=90, sigmaSpace=20)
    lab = cv2.cvtColor(filtered, cv2.COLOR_RGB2LAB)
    gray = lab[..., 0]
    gray = cv2.GaussianBlur(gray, (0, 0), 1.6)
    median = float(np.median(gray))
    lower = int(max(20, 0.72 * median))
    upper = int(min(210, 1.42 * median + 18))
    edges = cv2.Canny(gray, lower, max(lower + 20, upper), L2gradient=True)

    color_mag = np.zeros(gray.shape, dtype=np.float32)
    for channel in cv2.split(lab):
        gx = cv2.Sobel(channel, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(channel, cv2.CV_32F, 0, 1, ksize=3)
        color_mag += cv2.magnitude(gx, gy)
    strong = (color_mag > np.percentile(color_mag, 94)).astype(np.uint8) * 255
    edges = cv2.bitwise_or(cv2.bitwise_and(edges, strong), strong)

    # 先强降噪再连通域筛选，避免把压缩噪点和脏纹理误判成线稿。
    num, labels, stats, _ = cv2.connectedComponentsWithStats(edges, 8)
    cleaned = np.zeros_like(edges)
    min_area = max(18, int(edges.size * 0.00014))
    for idx in range(1, num):
        area = stats[idx, cv2.CC_STAT_AREA]
        width = stats[idx, cv2.CC_STAT_WIDTH]
        height = stats[idx, cv2.CC_STAT_HEIGHT]
        if area >= min_area and max(width, height) >= 12:
            cleaned[labels == idx] = 255
    if np.count_nonzero(cleaned) < max(12, int(edges.size * 0.0002)):
        cleaned = cv2.Canny(gray, max(12, lower // 2), max(40, upper), L2gradient=True)
    if np.count_nonzero(cleaned) < max(12, int(edges.size * 0.0002)):
        raw_lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        mag = np.zeros(gray.shape, dtype=np.float32)
        for channel in cv2.split(raw_lab):
            gx = cv2.Sobel(channel, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(channel, cv2.CV_32F, 0, 1, ksize=3)
            mag += cv2.magnitude(gx, gy)
        cleaned = (mag > np.percentile(mag, 92)).astype(np.uint8) * 255
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
    cleaned = cv2.dilate(cleaned, np.ones((2, 2), np.uint8), iterations=1)
    line = 255 - cleaned
    return np.dstack([line, line, line])

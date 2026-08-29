from __future__ import annotations

import cv2
import numpy as np


def generate(rgb: np.ndarray) -> np.ndarray:
    smooth = cv2.bilateralFilter(rgb, d=11, sigmaColor=80, sigmaSpace=18)
    smooth = cv2.pyrMeanShiftFiltering(smooth, sp=18, sr=34)
    lab = cv2.cvtColor(smooth, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.bilateralFilter(l, d=9, sigmaColor=50, sigmaSpace=15)
    flat = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2RGB)

    h, w = flat.shape[:2]
    pixels = flat.reshape((-1, 3)).astype(np.float32)
    k = int(np.clip(round(np.sqrt(h * w) / 90), 8, 18))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 18, 1.0)
    _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 2, cv2.KMEANS_PP_CENTERS)
    quantized = centers[labels.flatten()].reshape(flat.shape).astype(np.uint8)

    # 平涂图的目标是去掉脏噪点和碎色，不是改变角色/物体轮廓。
    return cv2.addWeighted(flat, 0.35, quantized, 0.65, 0)

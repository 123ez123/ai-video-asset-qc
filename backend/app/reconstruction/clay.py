from __future__ import annotations

import cv2
import numpy as np


def generate(depth_rgb: np.ndarray) -> np.ndarray:
    z = depth_rgb[..., 0].astype(np.float32) / 255.0
    z = cv2.GaussianBlur(z, (0, 0), 1.6)
    gx = cv2.Sobel(z, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(z, cv2.CV_32F, 0, 1, ksize=3)
    normal = np.dstack([-gx * 2.0, -gy * 2.0, np.ones_like(z)])
    normal /= np.linalg.norm(normal, axis=2, keepdims=True) + 1e-6
    light = np.array([-0.35, -0.45, 0.82], dtype=np.float32)
    light /= np.linalg.norm(light)
    shade = np.clip((normal @ light) * 0.75 + 0.32, 0, 1)
    clay = (shade[..., None] * np.array([225, 225, 220], dtype=np.float32)).clip(0, 255).astype(np.uint8)
    return clay

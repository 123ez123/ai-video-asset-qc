from __future__ import annotations

import cv2
import numpy as np


def generate(depth_rgb: np.ndarray) -> np.ndarray:
    z = depth_rgb[..., 0].astype(np.float32) / 255.0
    z = cv2.GaussianBlur(z, (0, 0), 2.0)
    gx = cv2.Sobel(z, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(z, cv2.CV_32F, 0, 1, ksize=3)
    normal = np.dstack([-gx * 3.2, -gy * 3.2, np.ones_like(z)])
    normal /= np.linalg.norm(normal, axis=2, keepdims=True) + 1e-6
    light = np.array([-0.42, -0.50, 0.76], dtype=np.float32)
    light /= np.linalg.norm(light)
    shade = np.clip((normal @ light) * 0.72 + 0.36, 0, 1)
    ambient = (0.74 + z * 0.18)[..., None]
    clay = (shade[..., None] * ambient * np.array([238, 238, 232], dtype=np.float32)).clip(0, 255).astype(np.uint8)
    return clay

from __future__ import annotations

import cv2
import numpy as np


def generate(depth_rgb: np.ndarray) -> np.ndarray:
    z = depth_rgb[..., 0].astype(np.float32) / 255.0
    z = cv2.GaussianBlur(z, (0, 0), 1.25)
    gx = cv2.Sobel(z, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(z, cv2.CV_32F, 0, 1, ksize=3)
    normal = np.dstack([-gx * 4.6, -gy * 4.6, np.ones_like(z)])
    normal /= np.linalg.norm(normal, axis=2, keepdims=True) + 1e-6
    light = np.array([-0.38, -0.52, 0.82], dtype=np.float32)
    light /= np.linalg.norm(light)
    diffuse = np.clip((normal @ light) * 0.58 + 0.52, 0, 1)

    large = cv2.GaussianBlur(z, (0, 0), 12.0)
    creases = cv2.normalize(np.abs(z - large), None, 0, 1, cv2.NORM_MINMAX)
    edge = cv2.normalize(cv2.magnitude(gx, gy), None, 0, 1, cv2.NORM_MINMAX)
    ambient = np.clip(0.72 + z * 0.26 - creases * 0.18 - edge * 0.10, 0.50, 1.0)

    # 白模图用真实深度做体积参考，统一成白色材质，只保留必要的空间起伏和接触阴影。
    value = np.clip(diffuse * ambient, 0, 1)
    value = cv2.GaussianBlur(value, (0, 0), 0.45)
    clay = (value[..., None] * np.array([244, 244, 238], dtype=np.float32)).clip(0, 255).astype(np.uint8)
    return clay

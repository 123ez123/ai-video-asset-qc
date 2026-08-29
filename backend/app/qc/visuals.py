from __future__ import annotations

import cv2
import numpy as np

from app.utils.image_utils import heatmap_rgb, luminance, normalize_map, srgb_to_float


def luminance_map(rgb: np.ndarray) -> np.ndarray:
    y = luminance(rgb, linear=True)
    g = (normalize_map(y) * 255).astype(np.uint8)
    return np.dstack([g, g, g])


def channel_strip(rgb: np.ndarray) -> np.ndarray:
    r = np.zeros_like(rgb)
    g = np.zeros_like(rgb)
    b = np.zeros_like(rgb)
    r[..., 0] = rgb[..., 0]
    g[..., 1] = rgb[..., 1]
    b[..., 2] = rgb[..., 2]
    return np.concatenate([r, g, b], axis=1)


def difference_map(rgb: np.ndarray, master: np.ndarray | None) -> np.ndarray | None:
    if master is None:
        return None
    m = cv2.resize(master, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_AREA)
    diff = np.mean(np.abs(srgb_to_float(rgb) - srgb_to_float(m)), axis=2)
    return heatmap_rgb(diff)

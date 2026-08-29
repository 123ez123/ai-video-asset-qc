from __future__ import annotations

import hashlib
import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps


SUPPORTED_MIME = {"image/jpeg", "image/png", "image/webp"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_image(data: bytes) -> tuple[np.ndarray, dict]:
    """读取用户图片副本并统一转为 sRGB RGB uint8；不会修改原图。"""
    with Image.open(io.BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img)
        meta = {
            "format": img.format,
            "mode": img.mode,
            "has_alpha": "A" in img.getbands(),
        }
        if img.mode in ("CMYK", "P"):
            img = img.convert("RGB")
        elif img.mode in ("RGBA", "LA"):
            bg = Image.new("RGBA", img.size, (0, 0, 0, 255))
            bg.alpha_composite(img.convert("RGBA"))
            img = bg.convert("RGB")
        elif img.mode != "RGB":
            img = img.convert("RGB")
        arr = np.asarray(img, dtype=np.uint8).copy()
        meta.update({"width": int(arr.shape[1]), "height": int(arr.shape[0]), "color_space": "sRGB"})
        return arr, meta


def srgb_to_float(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float32) / 255.0


def srgb_to_linear(rgb01: np.ndarray) -> np.ndarray:
    """sRGB 转线性 RGB，亮度/曝光分析用线性值更稳。"""
    return np.where(rgb01 <= 0.04045, rgb01 / 12.92, ((rgb01 + 0.055) / 1.055) ** 2.4)


def luminance(rgb: np.ndarray, linear: bool = True) -> np.ndarray:
    rgb01 = srgb_to_float(rgb)
    src = srgb_to_linear(rgb01) if linear else rgb01
    return (0.2126 * src[..., 0] + 0.7152 * src[..., 1] + 0.0722 * src[..., 2]).astype(np.float32)


def resize_for_analysis(rgb: np.ndarray, max_side: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale == 1.0:
        return rgb.copy()
    size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    return cv2.resize(rgb, size, interpolation=cv2.INTER_AREA)


def save_png(path: Path, rgb: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(path)


def normalize_map(values: np.ndarray) -> np.ndarray:
    values = np.nan_to_num(values.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    lo, hi = np.percentile(values, [1, 99])
    if hi <= lo + 1e-8:
        return np.zeros_like(values, dtype=np.float32)
    return np.clip((values - lo) / (hi - lo), 0, 1)


def heatmap_rgb(values: np.ndarray) -> np.ndarray:
    norm = (normalize_map(values) * 255).astype(np.uint8)
    bgr = cv2.applyColorMap(norm, cv2.COLORMAP_TURBO)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

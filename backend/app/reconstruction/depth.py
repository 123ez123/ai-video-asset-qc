from __future__ import annotations

import os
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image

from app.services.storage import MODEL_DIR


AI_MODEL_ID = "depth-anything/Depth-Anything-V2-Small-hf"


def generate_ai(rgb: np.ndarray, max_side: int = 1024) -> tuple[np.ndarray, dict]:
    import torch

    if os.getenv("QC_DISABLE_AI_DEPTH") == "1":
        raise RuntimeError("AI depth disabled by QC_DISABLE_AI_DEPTH=1")
    work = _resize_for_depth(rgb, max_side)
    image = Image.fromarray(work)
    preferred_device = _torch_device()
    try:
        depth_np, used_device = _infer_depth(image, work.shape[:2], preferred_device)
    except NotImplementedError:
        if preferred_device == "cpu":
            raise
        depth_np, used_device = _infer_depth(image, work.shape[:2], "cpu")
        used_device = f"cpu_after_{preferred_device}_failed"
    out = _normalize_depth(depth_np)
    if work.shape[:2] != rgb.shape[:2]:
        out = cv2.resize(out, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC)
    return np.dstack([out, out, out]), {
        "kind": "ai_relative_depth",
        "model": AI_MODEL_ID,
        "device": used_device,
        "max_side": max_side,
        "white_means": "nearer_relative_depth",
    }


def _infer_depth(image: Image.Image, target_size: tuple[int, int], device: str) -> tuple[np.ndarray, str]:
    import torch

    processor, model = _load_model(device)
    inputs = processor(images=image, return_tensors="pt").to(device)
    with torch.inference_mode():
        outputs = model(**inputs)
    # Apple MPS 目前缺少部分 bicubic 上采样算子；推理走 MPS，深度图放大固定回 CPU 做。
    predicted = outputs.predicted_depth.detach().float().cpu().unsqueeze(1)
    depth = torch.nn.functional.interpolate(predicted, size=target_size, mode="bicubic", align_corners=False)
    return depth.squeeze().numpy(), device


def generate(rgb: np.ndarray) -> np.ndarray:
    return generate_reference(rgb)


def generate_reference(rgb: np.ndarray) -> np.ndarray:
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


@lru_cache(maxsize=3)
def _load_model(device_name: str):
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    processor = AutoImageProcessor.from_pretrained(AI_MODEL_ID, cache_dir=str(MODEL_DIR))
    model = AutoModelForDepthEstimation.from_pretrained(AI_MODEL_ID, cache_dir=str(MODEL_DIR))
    model.to(torch.device(device_name))
    model.eval()
    return processor, model


def _torch_device() -> str:
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _resize_for_depth(rgb: np.ndarray, max_side: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale == 1.0:
        return rgb
    return cv2.resize(rgb, (max(1, round(w * scale)), max(1, round(h * scale))), interpolation=cv2.INTER_AREA)


def _normalize_depth(values: np.ndarray) -> np.ndarray:
    values = np.nan_to_num(values.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    lo, hi = np.percentile(values, [2, 98])
    if hi <= lo + 1e-8:
        return np.full(values.shape, 127, dtype=np.uint8)
    norm = np.clip((values - lo) / (hi - lo), 0, 1)
    return (norm * 255).astype(np.uint8)

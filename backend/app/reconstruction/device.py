from __future__ import annotations


def detect_device() -> dict:
    try:
        import torch

        if torch.cuda.is_available():
            return {"id": "cuda", "label": "NVIDIA CUDA", "available": True}
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return {"id": "mps", "label": "Apple MPS", "available": True}
    except Exception:
        pass
    return {"id": "cpu", "label": "CPU", "available": True}

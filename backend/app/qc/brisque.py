from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import MetricResult


def analyze(rgb: np.ndarray, cfg: dict) -> MetricResult:
    try:
        if not hasattr(cv2, "quality"):
            raise RuntimeError("OpenCV Quality module unavailable")
        raise RuntimeError("BRISQUE model files are not bundled in V0.1")
    except Exception as exc:
        return MetricResult(
            key="brisque",
            label="综合画质辅助项",
            raw=None,
            score=None,
            status="NA",
            explanation="本机未发现可用 BRISQUE 模型文件，该项不参与总分，整体分会按其他可用权重重新归一化。",
            evidence=f"BRISQUE 未启用原因：{exc}",
            recommendation="该项当前无数据；动画、CG、插画也不应只按自然图像统计下结论。",
        )

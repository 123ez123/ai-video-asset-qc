from __future__ import annotations

import os
import shutil
import ssl
import sys
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

import cv2
import certifi
import imageio.v2 as imageio
import numpy as np

from app.services.storage import MODEL_DIR, VIDEO_DIR, ensure_dirs


VIDEO_JOBS: dict[str, dict] = {}
LOCK = Lock()
EXECUTOR = ThreadPoolExecutor(max_workers=1)

VDA_ROOT = Path(__file__).resolve().parents[1] / "vendor" / "video_depth_anything"
CHECKPOINT_URL = "https://huggingface.co/depth-anything/Video-Depth-Anything-Small/resolve/main/video_depth_anything_vits.pth?download=true"
CHECKPOINT_NAME = "video_depth_anything_vits.pth"


def create_video_depth_job(data: bytes, filename: str, target_fps: int = 12, max_len: int = 96, max_res: int = 768) -> str:
    ensure_dirs()
    job_id = str(uuid.uuid4())
    work_dir = VIDEO_DIR / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    input_path = work_dir / _safe_filename(filename)
    input_path.write_bytes(data)
    output_path = work_dir / "depth_video.mp4"
    with LOCK:
        VIDEO_JOBS[job_id] = {
            "job_id": job_id,
            "status": "RUNNING",
            "progress": 0,
            "message": "准备处理视频",
            "filename": filename,
            "input_path": str(input_path),
            "output_path": str(output_path),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "error": None,
            "meta": {},
        }
    EXECUTOR.submit(_run_job, job_id, input_path, output_path, target_fps, max_len, max_res)
    return job_id


def get_video_depth_job(job_id: str) -> dict:
    with LOCK:
        if job_id not in VIDEO_JOBS:
            raise KeyError(job_id)
        return dict(VIDEO_JOBS[job_id])


def video_depth_output_path(job_id: str) -> Path:
    job = get_video_depth_job(job_id)
    path = Path(job["output_path"])
    if job["status"] != "DONE" or not path.exists():
        raise FileNotFoundError("depth video not ready")
    return path


def _run_job(job_id: str, input_path: Path, output_path: Path, target_fps: int, max_len: int, max_res: int) -> None:
    started = time.perf_counter()
    try:
        _update(job_id, progress=5, message="读取视频帧")
        frames, fps, input_meta = _read_video(input_path, target_fps=target_fps, max_len=max_len, max_res=max_res)
        _update(job_id, progress=20, message=f"已读取 {len(frames)} 帧")
        if os.getenv("QC_FAKE_VIDEO_DEPTH") == "1":
            depths = _fake_depths(frames)
            model_meta = {"model": "test_fake_depth", "device": "cpu", "mode": "fake"}
        else:
            _update(job_id, progress=35, message="加载 Video Depth Anything Small")
            depths, model_meta = _infer_video_depth(frames, fps)
        _update(job_id, progress=82, message="合成黑白深度视频")
        _write_depth_video(depths, output_path, fps)
        elapsed = round(time.perf_counter() - started, 2)
        _update(job_id, status="DONE", progress=100, message="处理完成", completed_at=datetime.now(timezone.utc).isoformat(), meta={**input_meta, **model_meta, "elapsed_seconds": elapsed})
    except Exception as exc:
        _update(job_id, status="FAILED", message=str(exc), error=str(exc), completed_at=datetime.now(timezone.utc).isoformat())


def _infer_video_depth(frames: np.ndarray, fps: float) -> tuple[np.ndarray, dict]:
    import torch

    if str(VDA_ROOT) not in sys.path:
        sys.path.insert(0, str(VDA_ROOT))
    from video_depth_anything.video_depth import VideoDepthAnything

    checkpoint = _ensure_checkpoint()
    if torch.cuda.is_available():
        device = "cuda"
    elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        device = "mps"
    else:
        device = "cpu"
    model = VideoDepthAnything(encoder="vits", features=64, out_channels=[48, 96, 192, 384], metric=False)
    model.load_state_dict(torch.load(checkpoint, map_location="cpu"), strict=True)
    model = model.to(device).eval()
    # Windows/NVIDIA 用 CUDA 半精度；Mac M1/M2 优先用 MPS 全精度；无显卡走 CPU，速度会慢。
    depths, output_fps = model.infer_video_depth(frames, fps, input_size=518, device=device, fp32=(device != "cuda"))
    return depths, {"model": "Video-Depth-Anything-Small", "device": device, "fps": output_fps, "mode": "relative_depth_video"}


def _ensure_checkpoint() -> Path:
    checkpoint_dir = MODEL_DIR / "video_depth_anything"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = checkpoint_dir / CHECKPOINT_NAME
    if checkpoint.exists() and checkpoint.stat().st_size > 10_000_000:
        return checkpoint
    # Mac/Windows 上 Python 的系统证书环境不完全一致；使用 certifi 可以减少首次下载权重时的证书错误。
    context = ssl.create_default_context(cafile=certifi.where())
    temp_path = checkpoint.with_suffix(".tmp")
    with urllib.request.urlopen(CHECKPOINT_URL, context=context, timeout=120) as response, temp_path.open("wb") as fh:
        shutil.copyfileobj(response, fh)
    temp_path.replace(checkpoint)
    return checkpoint


def _read_video(path: Path, target_fps: int, max_len: int, max_res: int) -> tuple[np.ndarray, float, dict]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError("无法读取视频文件")
    original_fps = cap.get(cv2.CAP_PROP_FPS) or 24
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    fps = min(target_fps, round(original_fps)) if target_fps > 0 else original_fps
    stride = max(1, round(original_fps / fps))
    frames = []
    index = 0
    while cap.isOpened():
        ok, frame = cap.read()
        if not ok:
            break
        if index % stride == 0:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb = _limit_resolution(rgb, max_res)
            frames.append(rgb)
            if max_len > 0 and len(frames) >= max_len:
                break
        index += 1
    cap.release()
    if not frames:
        raise ValueError("视频里没有可处理的帧")
    return np.stack(frames, axis=0), float(fps), {"input_fps": original_fps, "output_fps": float(fps), "input_frames": total_frames, "processed_frames": len(frames), "input_width": width, "input_height": height}


def _write_depth_video(depths: np.ndarray, output_path: Path, fps: float) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lo, hi = np.percentile(depths, [2, 98])
    denom = max(float(hi - lo), 1e-6)
    writer = imageio.get_writer(str(output_path), fps=fps, macro_block_size=1, codec="libx264", ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "18"])
    try:
        for depth in depths:
            frame = np.clip((depth - lo) / denom, 0, 1)
            gray = (frame * 255).astype(np.uint8)
            writer.append_data(np.dstack([gray, gray, gray]))
    finally:
        writer.close()


def _fake_depths(frames: np.ndarray) -> np.ndarray:
    gray = np.mean(frames.astype(np.float32), axis=3)
    return np.stack([cv2.GaussianBlur(frame, (0, 0), 3.0) for frame in gray], axis=0)


def _limit_resolution(rgb: np.ndarray, max_res: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    if max_res <= 0 or max(h, w) <= max_res:
        return rgb
    scale = max_res / max(h, w)
    return cv2.resize(rgb, (max(2, round(w * scale)), max(2, round(h * scale))), interpolation=cv2.INTER_AREA)


def _safe_filename(filename: str) -> str:
    name = Path(filename).name
    return "".join(c if c.isalnum() or c in "._-\u4e00-\u9fff" else "_" for c in name) or "input.mp4"


def _update(job_id: str, **updates) -> None:
    with LOCK:
        VIDEO_JOBS[job_id].update(updates)

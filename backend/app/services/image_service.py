from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from re import sub

import cv2
import numpy as np

from app.models.schemas import AnalysisResult, ImageInfo, MetricResult
from app.qc import QC_ENGINE_VERSION
from app.qc import brisque, contrast, edge_halo, exposure, flat_noise, high_frequency, noise_sigma, scorer, temporal_risk, visuals, white_balance
from app.reconstruction.scorer import reconstruction_need
from app.services.storage import ANALYSIS_DIR, MASTER_DIR, UPLOAD_DIR, VIS_DIR, ensure_dirs, read_json, write_json
from app.utils.config import load_config
from app.utils.image_utils import decode_image, resize_for_analysis, save_png, sha256_bytes


CURRENT_MASTER: dict[str, dict] = {}


def _cache_key(image_hash: str, cfg: dict, master_hash: str | None) -> str:
    return f"{image_hash}_{QC_ENGINE_VERSION}_{cfg['config_version']}_{master_hash or 'no-master'}"


def _safe_filename(filename: str) -> str:
    cleaned = sub(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+", "_", Path(filename).name)
    return cleaned or "asset.png"


def _result_path(analysis_id: str) -> Path:
    return ANALYSIS_DIR / f"{analysis_id}.json"


def upload_master(data: bytes, filename: str, scene_id: str = "default") -> dict:
    ensure_dirs()
    cfg = load_config()
    max_bytes = int(cfg["analysis"].get("max_upload_bytes", 104857600))
    if len(data) > max_bytes:
        raise ValueError(f"File too large: {len(data)} bytes > {max_bytes} bytes")
    image_hash = sha256_bytes(data)
    rgb, meta = decode_image(data)
    path = MASTER_DIR / f"{scene_id}_{image_hash[:16]}.png"
    save_png(path, rgb)
    CURRENT_MASTER[scene_id] = {"path": str(path), "hash": image_hash, "filename": filename, "image": meta}
    return {"scene_id": scene_id, "master_id": image_hash, "filename": filename, "path": str(path), "image": meta}


def _load_master(scene_id: str = "default") -> tuple[np.ndarray | None, dict]:
    info = CURRENT_MASTER.get(scene_id)
    if not info or not Path(info["path"]).exists():
        return None, {"scene_id": scene_id, "enabled": False, "master_hash": None, "filename": None}
    bgr = cv2.imread(info["path"], cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB) if bgr is not None else None
    return rgb, {"scene_id": scene_id, "enabled": rgb is not None, "master_hash": info["hash"], "filename": info["filename"]}


def analyze_image(data: bytes, filename: str, batch_id: str | None = None, scene_id: str = "default") -> AnalysisResult:
    ensure_dirs()
    cfg = load_config()
    max_bytes = int(cfg["analysis"].get("max_upload_bytes", 104857600))
    if len(data) > max_bytes:
        raise ValueError(f"File too large: {len(data)} bytes > {max_bytes} bytes")
    image_hash = sha256_bytes(data)
    master, master_info = _load_master(scene_id)
    cache_name = _cache_key(image_hash, cfg, master_info.get("master_hash"))
    for path in ANALYSIS_DIR.glob(f"*.json"):
        item = read_json(path)
        if item.get("cache_key") == cache_name:
            item["cache_hit"] = True
            item["original_filename"] = filename
            if batch_id:
                item["batch_id"] = batch_id
            return AnalysisResult.model_validate(item)

    rgb, meta = decode_image(data)
    megapixels = (rgb.shape[0] * rgb.shape[1]) / 1_000_000
    if megapixels > cfg["analysis"]["max_upload_megapixels"]:
        raise ValueError(f"Image too large: {megapixels:.1f}MP")
    analysis_id = str(uuid.uuid4())
    original_copy = UPLOAD_DIR / f"{analysis_id}_{_safe_filename(filename)}"
    original_copy.write_bytes(data)
    work = resize_for_analysis(rgb, int(cfg["analysis"]["max_side"]))
    master_work = resize_for_analysis(master, int(cfg["analysis"]["max_side"])) if master is not None else None
    if master_work is not None and master_work.shape[:2] != work.shape[:2]:
        master_work = cv2.resize(master_work, (work.shape[1], work.shape[0]), interpolation=cv2.INTER_AREA)

    vis_dir = VIS_DIR / analysis_id
    visual_paths: dict[str, str] = {}
    save_png(vis_dir / "original.png", work)
    visual_paths["original"] = f"/api/analysis/{analysis_id}/visualization/original"
    if master_work is not None:
        save_png(vis_dir / "reference.png", master_work)
        visual_paths["reference"] = f"/api/analysis/{analysis_id}/visualization/reference"

    metrics: list[MetricResult] = []
    detectors = []
    try:
        m, h = flat_noise.analyze(work, cfg); metrics.append(m); save_png(vis_dir / "flat_noise.png", h); visual_paths["flat_noise"] = f"/api/analysis/{analysis_id}/visualization/flat_noise"
    except Exception as exc:
        metrics.append(_failed_metric("flat_noise", "平坦区域噪声", exc))
    try:
        metrics.append(noise_sigma.analyze(work, cfg))
    except Exception as exc:
        metrics.append(_failed_metric("noise_sigma", "整体噪声强度", exc))
    try:
        m, h = high_frequency.analyze(work, cfg); metrics.append(m); save_png(vis_dir / "high_frequency.png", h); visual_paths["high_frequency"] = f"/api/analysis/{analysis_id}/visualization/high_frequency"
    except Exception as exc:
        metrics.append(_failed_metric("high_frequency", "高频碎纹理", exc))
    try:
        m, h = edge_halo.analyze(work, cfg); metrics.append(m); save_png(vis_dir / "edge_halo.png", h); visual_paths["edge_halo"] = f"/api/analysis/{analysis_id}/visualization/edge_halo"
    except Exception as exc:
        metrics.append(_failed_metric("edge_halo", "边缘光晕 / 过锐", exc))
    for fn in [brisque.analyze, white_balance.analyze, contrast.analyze, exposure.analyze]:
        try:
            if fn in [white_balance.analyze, contrast.analyze, exposure.analyze]:
                metrics.append(fn(work, cfg, master_work))
            else:
                metrics.append(fn(work, cfg))
        except Exception as exc:
            metrics.append(_failed_metric(fn.__module__.split(".")[-1], fn.__name__, exc))
    try:
        m, h = temporal_risk.analyze(work, cfg); metrics.append(m); save_png(vis_dir / "temporal.png", h); visual_paths["temporal"] = f"/api/analysis/{analysis_id}/visualization/temporal"
    except Exception as exc:
        metrics.append(_failed_metric("temporal", "视频闪烁风险", exc))

    save_png(vis_dir / "luminance.png", visuals.luminance_map(work)); visual_paths["luminance"] = f"/api/analysis/{analysis_id}/visualization/luminance"
    save_png(vis_dir / "rgb_channels.png", visuals.channel_strip(work)); visual_paths["rgb_channels"] = f"/api/analysis/{analysis_id}/visualization/rgb_channels"
    diff = visuals.difference_map(work, master_work)
    if diff is not None:
        save_png(vis_dir / "difference.png", diff); visual_paths["difference"] = f"/api/analysis/{analysis_id}/visualization/difference"

    overall = scorer.weighted_overall(metrics, cfg)
    status, risks = scorer.apply_status(overall, metrics, cfg)
    need, need_reason = reconstruction_need(metrics, cfg)
    scores = {m.key: (round(m.score, 1) if m.score is not None else None) for m in metrics}
    scores["overall"] = overall
    result = AnalysisResult(
        analysis_id=analysis_id,
        batch_id=batch_id,
        image_hash=image_hash,
        original_filename=filename,
        image=ImageInfo(**meta),
        master=master_info,
        scores=scores,
        raw_metrics={m.key: (round(m.raw, 6) if m.raw is not None else None) for m in metrics},
        metrics=metrics,
        categories=scorer.categories(metrics),
        overall_score=overall,
        status=status,
        risks=risks,
        top_risks=scorer.top_risks(metrics),
        recommendations=scorer.recommendations(metrics),
        reconstruction_need=need,
        reconstruction_reason=need_reason,
        reconstruction_pack={},
        visualizations=visual_paths,
        engine_version=QC_ENGINE_VERSION,
        config_version=cfg["config_version"],
        algorithm_version=QC_ENGINE_VERSION,
        timestamp=datetime.now(timezone.utc).isoformat(),
        video_outcome={
            "video_dirty_label": None,
            "video_model": None,
            "video_model_version": None,
            "generation_settings": None,
        },
    )
    payload = result.model_dump()
    payload["cache_key"] = cache_name
    write_json(_result_path(analysis_id), payload)
    return result


def _failed_metric(key: str, label: str, exc: Exception) -> MetricResult:
    return MetricResult(key=key, label=label, raw=None, score=None, status="NA", explanation="该检测器执行失败，整体分会按可用权重重新归一化。", evidence=str(exc), recommendation="检查输入图片或依赖环境后重新分析。")


def get_analysis(analysis_id: str) -> AnalysisResult:
    return AnalysisResult.model_validate(read_json(_result_path(analysis_id)))


def visualization_path(analysis_id: str, kind: str) -> Path:
    path = VIS_DIR / analysis_id / f"{kind}.png"
    if not path.exists():
        raise FileNotFoundError(kind)
    return path

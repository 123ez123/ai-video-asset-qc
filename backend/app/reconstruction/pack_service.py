from __future__ import annotations

import json
import uuid
import zipfile
import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from app.reconstruction import DEPTH_MODEL_VERSION, RECONSTRUCTION_ENGINE_VERSION
from app.reconstruction import clay, depth, flat, line
from app.reconstruction.device import detect_device
from app.services.image_service import get_analysis
from app.services.storage import ANALYSIS_DIR, RECON_DIR, UPLOAD_DIR, VIS_DIR, read_json, write_json
from app.utils.config import load_config
from app.utils.image_utils import decode_image, resize_for_analysis, save_png


PACK_JOBS: dict[str, dict] = {}
LOCK = Lock()


def _pack_cache_key(image_hash: str, config_version: str) -> str:
    return f"{image_hash}_{RECONSTRUCTION_ENGINE_VERSION}_{config_version}_{DEPTH_MODEL_VERSION}"


def _pack_dir(analysis_id: str) -> Path:
    return RECON_DIR / analysis_id


def _metadata_path(analysis_id: str) -> Path:
    return _pack_dir(analysis_id) / "metadata.json"


def get_pack(analysis_id: str) -> dict:
    path = _metadata_path(analysis_id)
    if not path.exists():
        result = get_analysis(analysis_id)
        return {
            "analysis_id": analysis_id,
            "reconstruction_need": result.reconstruction_need,
            "status": "NOT_STARTED" if result.reconstruction_need != "NONE" else "NOT_NEEDED",
            "outputs": {},
            "errors": {},
        }
    return read_json(path)


def generate_pack(analysis_id: str) -> dict:
    cfg = load_config()
    result = get_analysis(analysis_id)
    config_version = str(cfg.get("reconstruction", {}).get("config_version", "0.1.0-local"))
    cache_key = _pack_cache_key(result.image_hash, config_version)
    existing = get_pack(analysis_id)
    if existing.get("cache_key") == cache_key and existing.get("status") in {"COMPLETED", "PARTIAL"} and _cache_has_requested_depth(existing, cfg):
        _write_pack_to_analysis(analysis_id, existing)
        return existing

    pack_dir = _pack_dir(analysis_id)
    pack_dir.mkdir(parents=True, exist_ok=True)
    rgb = _source_rgb(analysis_id, int(cfg.get("reconstruction", {}).get("max_side", 2048)))

    outputs: dict[str, str] = {}
    errors: dict[str, str] = {}
    warnings: dict[str, str] = {}
    device = detect_device()
    generated_depth = None
    depth_info: dict = {}
    steps = [
        ("flat", "flat.png", lambda: flat.generate(rgb)),
        ("line_clean", "line_clean.png", lambda: line.generate(rgb)),
        ("depth", "depth.png", lambda: _generate_depth(rgb, cfg, warnings)),
    ]
    for key, filename, fn in steps:
        try:
            out = fn()
            if key == "depth":
                generated_depth, depth_info = out
                out = generated_depth
            save_png(pack_dir / filename, out)
            outputs[key] = f"/api/reconstruction/{analysis_id}/asset/{key}"
        except Exception as exc:
            errors[key] = str(exc)
    try:
        if generated_depth is None:
            errors["clay"] = "Depth unavailable; clay skipped."
        else:
            out = clay.generate(generated_depth)
            save_png(pack_dir / "clay.png", out)
            outputs["clay"] = f"/api/reconstruction/{analysis_id}/asset/clay"
    except Exception as exc:
        errors["clay"] = str(exc)

    save_png(pack_dir / "original.png", rgb)
    write_json(pack_dir / "qc.json", result.model_dump())
    status = "COMPLETED" if len(outputs) == 4 else ("PARTIAL" if outputs else "FAILED")
    metadata = {
        "analysis_id": analysis_id,
        "reconstruction_need": result.reconstruction_need,
        "status": status,
        "engine_version": RECONSTRUCTION_ENGINE_VERSION,
        "config_version": config_version,
        "depth_model": DEPTH_MODEL_VERSION,
        "depth_info": depth_info,
        "device": device,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cache_key": cache_key,
        "outputs": outputs,
        "errors": errors,
        "warnings": warnings,
        "zip": f"/api/reconstruction/{analysis_id}/zip" if outputs else None,
    }
    write_json(_metadata_path(analysis_id), metadata)
    _write_pack_to_analysis(analysis_id, metadata)
    return metadata


def _source_rgb(analysis_id: str, max_side: int):
    candidates = sorted(UPLOAD_DIR.glob(f"{analysis_id}_*"))
    if candidates:
        rgb, _ = decode_image(candidates[0].read_bytes())
        return resize_for_analysis(rgb, max_side)
    fallback = VIS_DIR / analysis_id / "original.png"
    if fallback.exists():
        rgb, _ = decode_image(fallback.read_bytes())
        return rgb
    raise FileNotFoundError("original uploaded image not found")


def _generate_depth(rgb, cfg: dict, warnings: dict[str, str]):
    depth_cfg = cfg.get("reconstruction", {}).get("depth", {})
    max_side = int(depth_cfg.get("max_side", 1024))
    provider = str(depth_cfg.get("provider", "depth_anything_v2_small_hf"))
    if provider == "depth_anything_v2_small_hf":
        try:
            return depth.generate_ai(rgb, max_side=max_side)
        except Exception as exc:
            if not depth_cfg.get("fallback_to_reference", True):
                raise
            # M1/Windows 首次下载模型、网络失败或设备不支持时，先回退到旧参考算法，避免整包中断。
            warnings["depth"] = f"AI depth failed; used local reference depth. {exc}"
    return depth.generate_reference(rgb), {
        "kind": "local_luminance_reference",
        "model": "opencv_luminance_depth_reference_v0.2",
        "device": "cpu",
        "max_side": max_side,
        "white_means": "estimated_nearer_area_not_true_depth",
    }


def _cache_has_requested_depth(pack: dict, cfg: dict) -> bool:
    provider = str(cfg.get("reconstruction", {}).get("depth", {}).get("provider", "depth_anything_v2_small_hf"))
    if provider == "depth_anything_v2_small_hf":
        # 如果之前因为 M1/Windows 设备问题退回了明暗参考，不复用缓存，下一次继续尝试真正 AI 深度。
        return pack.get("depth_info", {}).get("kind") == "ai_relative_depth"
    return True


def _write_pack_to_analysis(analysis_id: str, pack: dict) -> None:
    path = ANALYSIS_DIR / f"{analysis_id}.json"
    data = read_json(path)
    data["reconstruction_pack"] = pack
    write_json(path, data)


def asset_path(analysis_id: str, kind: str) -> Path:
    mapping = {"original": "original.png", "flat": "flat.png", "line_clean": "line_clean.png", "depth": "depth.png", "clay": "clay.png", "qc": "qc.json"}
    if kind not in mapping:
        raise FileNotFoundError(kind)
    path = _pack_dir(analysis_id) / mapping[kind]
    if not path.exists():
        raise FileNotFoundError(kind)
    return path


def pack_zip(analysis_id: str) -> Path:
    pack = get_pack(analysis_id)
    if pack.get("status") not in {"COMPLETED", "PARTIAL"}:
        pack = generate_pack(analysis_id)
    result = get_analysis(analysis_id)
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in Path(result.original_filename).stem) or "asset"
    zip_path = _pack_dir(analysis_id) / f"{safe_name}_reconstruction_pack.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        root = f"{safe_name}_reconstruction"
        for name in ["original.png", "flat.png", "line_clean.png", "depth.png", "clay.png", "qc.json", "metadata.json"]:
            path = _pack_dir(analysis_id) / name
            if path.exists():
                z.write(path, f"{root}/{name}")
    return zip_path


def create_pack_batch(analysis_ids: list[str]) -> str:
    from app.services.batch_service import EXECUTOR

    job_id = str(uuid.uuid4())
    with LOCK:
        PACK_JOBS[job_id] = {"job_id": job_id, "total": len(analysis_ids), "completed": 0, "failed": 0, "status": "RUNNING", "analysis_ids": analysis_ids, "errors": []}
    EXECUTOR.submit(_run_pack_batch, job_id, analysis_ids)
    return job_id


def _run_pack_batch(job_id: str, analysis_ids: list[str]) -> None:
    for analysis_id in analysis_ids:
        try:
            generate_pack(analysis_id)
            with LOCK:
                PACK_JOBS[job_id]["completed"] += 1
        except Exception as exc:
            with LOCK:
                PACK_JOBS[job_id]["completed"] += 1
                PACK_JOBS[job_id]["failed"] += 1
                PACK_JOBS[job_id]["errors"].append({"analysis_id": analysis_id, "error": str(exc)})
    with LOCK:
        PACK_JOBS[job_id]["status"] = "DONE"


def get_pack_batch(job_id: str) -> dict:
    with LOCK:
        if job_id not in PACK_JOBS:
            raise KeyError(job_id)
        data = dict(PACK_JOBS[job_id])
    data["packs"] = [get_pack(aid) for aid in data["analysis_ids"]]
    return data


def pack_batch_zip(job_id: str) -> Path:
    data = get_pack_batch(job_id)
    zip_path = RECON_DIR / f"batch_{job_id}_reconstruction_packs.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        summary = io.StringIO()
        writer = csv.writer(summary)
        writer.writerow(["filename", "reconstruction_need", "pack_status", "error"])
        for analysis_id in data["analysis_ids"]:
            result = get_analysis(analysis_id)
            pack = get_pack(analysis_id)
            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in Path(result.original_filename).stem) or analysis_id
            error = "; ".join(pack.get("errors", {}).values())
            writer.writerow([result.original_filename, result.reconstruction_need, pack.get("status"), error])
            for name in ["original.png", "flat.png", "line_clean.png", "depth.png", "clay.png", "qc.json", "metadata.json"]:
                path = _pack_dir(analysis_id) / name
                if path.exists():
                    z.write(path, f"batch_{job_id}/{safe}/{name}")
        z.writestr(f"batch_{job_id}/summary.csv", summary.getvalue())
    return zip_path

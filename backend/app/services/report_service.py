from __future__ import annotations

import csv
import base64
import html
import json
from pathlib import Path

from app.services.batch_service import get_batch
from app.services.image_service import get_analysis
from app.services.storage import EXPORT_DIR, VIS_DIR


CSV_FIELDS = [
    "filename", "overall_score", "status",
    "flat_noise_score", "flat_noise_raw",
    "noise_sigma_score", "noise_sigma_raw",
    "high_frequency_score", "high_frequency_raw",
    "halo_score", "halo_raw",
    "brisque_score", "brisque_raw",
    "white_balance_score", "temperature_bias", "tint_bias",
    "contrast_score", "contrast_delta",
    "exposure_score", "exposure_delta",
    "temporal_score", "warnings",
]


def export_batch(batch_id: str, fmt: str, base_url: str = "") -> Path:
    batch = get_batch(batch_id)
    results = [get_analysis(aid) for aid in batch.analysis_ids]
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    if fmt == "csv":
        path = EXPORT_DIR / f"{batch_id}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for r in results:
                writer.writerow(_csv_row(r))
        return path
    if fmt == "json":
        path = EXPORT_DIR / f"{batch_id}.json"
        path.write_text(json.dumps([r.model_dump() for r in results], ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    if fmt == "html":
        path = EXPORT_DIR / f"{batch_id}.html"
        path.write_text(_html_report(results), encoding="utf-8")
        return path
    raise ValueError("format must be csv, json, or html")


def _csv_row(r) -> dict:
    s, raw = r.scores, r.raw_metrics
    return {
        "filename": r.original_filename,
        "overall_score": r.overall_score,
        "status": r.status,
        "flat_noise_score": s.get("flat_noise"),
        "flat_noise_raw": raw.get("flat_noise"),
        "noise_sigma_score": s.get("noise_sigma"),
        "noise_sigma_raw": raw.get("noise_sigma"),
        "high_frequency_score": s.get("high_frequency"),
        "high_frequency_raw": raw.get("high_frequency"),
        "halo_score": s.get("edge_halo"),
        "halo_raw": raw.get("edge_halo"),
        "brisque_score": s.get("brisque"),
        "brisque_raw": raw.get("brisque"),
        "white_balance_score": s.get("white_balance"),
        "temperature_bias": raw.get("white_balance"),
        "tint_bias": raw.get("white_balance"),
        "contrast_score": s.get("contrast"),
        "contrast_delta": raw.get("contrast"),
        "exposure_score": s.get("exposure"),
        "exposure_delta": raw.get("exposure"),
        "temporal_score": s.get("temporal"),
        "warnings": " | ".join(r.top_risks),
    }


def _html_report(results: list) -> str:
    cards = []
    for r in results:
        metrics = "".join(f"<li><b>{html.escape(m.label)}</b>：{m.score if m.score is not None else '无数据'} - {html.escape(_metric_status_cn(m.status))}</li>" for m in r.metrics)
        risks = "".join(f"<li>{html.escape(x)}</li>" for x in r.top_risks) or "<li>未发现主要风险</li>"
        img = _data_uri(r.analysis_id, "original")
        heat = _data_uri(r.analysis_id, "flat_noise") or img
        cards.append(f"""
        <section class="card">
          <div><img src="{img}"><img src="{heat}"></div>
          <h2>{html.escape(r.original_filename)}</h2>
          <p class="score">{r.overall_score} / 100 <span>{html.escape(_status_cn(r.status))}</span></p>
          <h3>主要风险</h3><ol>{risks}</ol>
          <h3>检测指标</h3><ul>{metrics}</ul>
          <h3>处理建议</h3><p>{html.escape(' '.join(r.recommendations))}</p>
        </section>""")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>AI 视频资产质检报告</title>
    <style>body{{font-family:Arial,sans-serif;background:#11161d;color:#e8eef5;margin:24px}}.card{{border:1px solid #303946;padding:16px;margin:16px 0;border-radius:6px;background:#171d25}}img{{max-width:260px;max-height:220px;margin-right:12px}}.score{{font-size:24px;font-weight:700}}span{{margin-left:12px;color:#8dd69b}}li{{margin:4px 0}}</style>
    </head><body><h1>AI 视频资产质检报告</h1>{''.join(cards)}</body></html>"""


def _status_cn(status: str) -> str:
    return {"PASS": "通过", "REVIEW": "需复查", "FAIL": "不通过"}.get(status, status)


def _metric_status_cn(status: str) -> str:
    return {"PASS": "通过", "WARNING": "警告", "FAIL": "不通过", "NA": "无数据"}.get(status, status)


def _data_uri(analysis_id: str, kind: str) -> str:
    path = VIS_DIR / analysis_id / f"{kind}.png"
    if not path.exists():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"

from __future__ import annotations

import re

from app.models.schemas import MetricResult, Risk


def weighted_overall(metrics: list[MetricResult], cfg: dict) -> float:
    weights = cfg["weights"]
    available = [(m, float(weights.get(m.key, 0))) for m in metrics if m.score is not None and weights.get(m.key, 0) > 0]
    total_weight = sum(w for _, w in available)
    if total_weight <= 0:
        return 0.0
    return round(sum(float(m.score) * w for m, w in available) / total_weight, 1)


def apply_status(overall: float, metrics: list[MetricResult], cfg: dict) -> tuple[str, list[Risk]]:
    rules = cfg["critical_rules"]
    by_key = {m.key: m for m in metrics}
    risks: list[Risk] = []
    for key, min_score, label in [
        ("flat_noise", rules["flat_noise_min"], "FLAT_NOISE_CRITICAL"),
        ("high_frequency", rules["high_frequency_min"], "HIGH_FREQUENCY_CRITICAL"),
    ]:
        metric = by_key.get(key)
        if metric and metric.score is not None and metric.score < min_score:
            risks.append(Risk(type=label, severity="HIGH", message=f"严重问题：{metric.label} 分数低于硬性阈值（{metric.score:.1f}）"))
    edge_halo = by_key.get("edge_halo")
    if edge_halo and edge_halo.score is not None and edge_halo.score < rules["edge_halo_min"]:
        severity = "MEDIUM" if _looks_like_clean_render(by_key, overall) else "HIGH"
        prefix = "需复查" if severity == "MEDIUM" else "严重问题"
        risks.append(Risk(type="EDGE_HALO_CRITICAL", severity=severity, message=f"{prefix}：{edge_halo.label} 分数低于硬性阈值（{edge_halo.score:.1f}）"))
    exposure = by_key.get("exposure")
    if exposure and exposure.evidence:
        clips = [float(x) for x in re.findall(r"裁切：([0-9.]+)%", exposure.evidence)]
        if clips and max(clips) >= float(rules["exposure_clip_fail_pct"]):
            risks.append(Risk(type="EXPOSURE_CLIPPING_CRITICAL", severity="HIGH", message=f"严重问题：曝光裁切达到 {max(clips):.2f}%"))
    if any(r.severity == "HIGH" for r in risks):
        return "FAIL", risks
    if risks:
        return "REVIEW", risks
    if overall >= cfg["thresholds"]["overall_pass"]:
        return "PASS", risks
    if overall >= cfg["thresholds"]["overall_review"]:
        return "REVIEW", risks
    return "FAIL", risks


def _looks_like_clean_render(by_key: dict[str, MetricResult], overall: float) -> bool:
    """干净 3D/插画常有很强的窗框、金属、家具边缘；不能只因强边缘一票否决。"""
    def score(key: str, fallback: float = 0.0) -> float:
        metric = by_key.get(key)
        return float(metric.score) if metric and metric.score is not None else fallback

    return (
        overall >= 60
        and score("flat_noise") >= 80
        and score("noise_sigma") >= 85
        and score("contrast") >= 85
        and score("exposure") >= 85
        and score("high_frequency") >= 35
    )


def categories(metrics: list[MetricResult]) -> dict[str, float]:
    values = {m.key: float(m.score or 0) for m in metrics}
    def avg(keys: list[str]) -> float:
        nums = [values[k] for k in keys if k in values]
        return round(sum(nums) / len(nums), 1) if nums else 0.0
    return {
        "画面干净度": avg(["flat_noise", "noise_sigma", "high_frequency", "temporal"]),
        "锐化风险": avg(["edge_halo", "high_frequency"]),
        "色彩一致性": avg(["white_balance"]),
        "明暗光比": avg(["contrast", "exposure"]),
    }


def top_risks(metrics: list[MetricResult], limit: int = 3) -> list[str]:
    risky = [m for m in metrics if m.score is not None and m.status != "PASS"]
    risky.sort(key=lambda m: float(m.score or 0))
    return [f"{m.label} {_status_cn(m.status)}：{m.evidence}" for m in risky[:limit]]


def recommendations(metrics: list[MetricResult]) -> list[str]:
    by_key = {m.key: m for m in metrics}
    recs: list[str] = []
    flat_bad = (by_key.get("flat_noise") and (by_key["flat_noise"].score or 100) < 70)
    hf_bad = (by_key.get("high_frequency") and (by_key["high_frequency"].score or 100) < 70)
    if flat_bad and hf_bad:
        recs.append("疑似多代生成或 AI 超分污染：不建议继续锐化，建议回到较干净母版或重新构建 Video Master。")
    for key in ["edge_halo", "white_balance", "contrast", "exposure", "temporal"]:
        metric = by_key.get(key)
        if metric and metric.status in {"WARNING", "FAIL"} and metric.recommendation not in recs:
            recs.append(metric.recommendation)
    return recs[:4]


def _status_cn(status: str) -> str:
    return {"PASS": "通过", "WARNING": "警告", "FAIL": "不通过", "NA": "无数据"}.get(status, status)

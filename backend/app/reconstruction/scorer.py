from __future__ import annotations

from app.models.schemas import MetricResult


POLLUTION_KEYS = ["flat_noise", "high_frequency", "edge_halo", "temporal"]
TONE_KEYS = ["white_balance", "contrast", "exposure"]


def reconstruction_need(metrics: list[MetricResult], cfg: dict) -> tuple[str, str]:
    recon_cfg = cfg.get("reconstruction", {}).get("need", {})
    scores = {m.key: m.score for m in metrics}
    pollution = [scores.get(k) for k in POLLUTION_KEYS if scores.get(k) is not None]
    tone = [scores.get(k) for k in TONE_KEYS if scores.get(k) is not None]
    if not pollution:
        return "NONE", "没有可用的纹理污染指标，暂不建议生成重建辅助图。"

    optional_at = float(recon_cfg.get("optional_score", 75))
    recommended_at = float(recon_cfg.get("recommended_score", 55))
    strong_at = float(recon_cfg.get("strong_score", 35))
    strong_count = int(recon_cfg.get("strong_count", 2))
    warning_count_recommended = int(recon_cfg.get("warning_count_recommended", 2))

    bad = sum(1 for s in pollution if s < recommended_at)
    severe = sum(1 for s in pollution if s < strong_at)
    warnings = sum(1 for s in pollution if s < optional_at)
    tone_bad = sum(1 for s in tone if s is not None and s < optional_at)

    if severe >= strong_count:
        return "STRONGLY_RECOMMENDED", "平坦噪声、高频碎纹理、边缘光晕或视频闪烁风险中存在多项严重异常，强烈建议生成重建辅助图。"
    if bad >= 1 or warnings >= warning_count_recommended:
        return "RECOMMENDED", "检测到纹理污染或稳定性风险，建议生成重建辅助图用于重新制作参考。"
    if warnings >= 1:
        return "OPTIONAL", "存在轻度纹理污染风险，可按需要生成重建辅助图。"
    if tone_bad > 0:
        return "NONE", "图片结构本身较干净，主要问题偏向色彩、曝光或对比度，建议使用传统调色校正，不建议重建。"
    return "NONE", "未发现明显需要重建的纹理污染风险。"

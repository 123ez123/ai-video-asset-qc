from __future__ import annotations

import math


def clamp_score(value: float) -> float:
    if math.isnan(value) or math.isinf(value):
        return 0.0
    return max(0.0, min(100.0, float(value)))


def badness_to_score(raw: float, bad_at: float, power: float = 1.0) -> float:
    if bad_at <= 0:
        return 0.0
    return clamp_score(100.0 * (1.0 - min(1.0, max(0.0, raw / bad_at)) ** power))


def score_status(score: float | None, pass_at: float = 85, warning_at: float = 70) -> str:
    if score is None:
        return "NA"
    if score >= pass_at:
        return "PASS"
    if score >= warning_at:
        return "WARNING"
    return "FAIL"

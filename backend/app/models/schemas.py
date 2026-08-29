from __future__ import annotations

from pydantic import BaseModel, Field


class MetricResult(BaseModel):
    key: str
    label: str
    raw: float | None
    score: float | None
    status: str
    explanation: str
    evidence: str
    recommendation: str
    visualization: str | None = None


class Risk(BaseModel):
    type: str
    severity: str
    message: str


class ImageInfo(BaseModel):
    width: int
    height: int
    color_space: str = "sRGB"
    mode: str | None = None
    format: str | None = None
    has_alpha: bool = False


class AnalysisResult(BaseModel):
    analysis_id: str
    batch_id: str | None = None
    image_hash: str
    original_filename: str
    image: ImageInfo
    master: dict = Field(default_factory=dict)
    scores: dict[str, float | None]
    raw_metrics: dict[str, float | None]
    metrics: list[MetricResult]
    categories: dict[str, float]
    overall_score: float
    status: str
    risks: list[Risk]
    top_risks: list[str]
    recommendations: list[str]
    reconstruction_need: str = "NONE"
    reconstruction_reason: str = ""
    reconstruction_pack: dict = Field(default_factory=dict)
    visualizations: dict[str, str]
    engine_version: str
    config_version: str
    algorithm_version: str
    timestamp: str
    cache_hit: bool = False
    video_outcome: dict = Field(default_factory=dict)


class BatchStatus(BaseModel):
    job_id: str
    total: int
    completed: int
    failed: int
    status: str
    analysis_ids: list[str]
    errors: list[dict]

"""Response shapes for the admin AI-quality screen. Owner: Person 5."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class NLQueryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    question: str
    generated_sql: str | None
    status: str  # ok | flagged (no results) | failed (error)
    error: str | None
    result_count: int | None
    latency_ms: int | None
    fixed_sql: str | None
    reviewed_by: int | None
    in_training: bool = False
    created_at: datetime


class FixPreviewHotel(BaseModel):
    hotel_id: int
    hotel_name: str


class FixOut(BaseModel):
    query: NLQueryOut
    result_count: int
    preview: list[FixPreviewHotel]  # first hotels the fixed SQL returns


class TrainingExampleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    sql: str
    source_query_id: int | None
    added_by: int | None
    created_at: datetime


class SearchMetrics(BaseModel):
    total: int
    ok: int
    flagged: int
    failed: int
    success_rate: float | None  # ok / total
    avg_latency_ms: float | None
    p95_latency_ms: int | None
    last_7_days: int
    fixed_by_admin: int


class ScanMetrics(BaseModel):
    total: int
    recognized: int
    not_sure: int
    labeled_by_admin: int
    waiting_review: int
    avg_confidence: float | None
    threshold: float


class ChatMetrics(BaseModel):
    messages: int
    changes_proposed: int
    kept: int
    undone: int
    keep_rate: float | None  # kept / changes that got a decision


class TrainingMetrics(BaseModel):
    nl2sql_examples: int
    place_images: int
    images_from_scans: int


class MetricsOut(BaseModel):
    search: SearchMetrics
    scans: ScanMetrics
    chat: ChatMetrics
    training: TrainingMetrics


class UsageRow(BaseModel):
    day: date
    feature: str  # chat | search | qa | scan | embeddings
    model: str
    calls: int = Field(description="Answered by the provider")
    failures: int = Field(description="Reached the provider, then failed (timeout, 5xx)")
    skipped: int = Field(description="Answered by the rules without asking: breaker open, busy, or over the limit")
    prompt_tokens: int
    completion_tokens: int
    avg_ms: int | None = Field(None, description="Average time of an answered call (OBS-003)")
    cost_usd: float | None = Field(None, description="Estimated from LLM_PRICES; null when the model isn't priced")


class UsageOut(BaseModel):
    """AI-001: what the model was asked, per day and feature, and today's count against the daily limit."""

    daily_limit: int = Field(description="Calls that may reach the model per day, whole site; 0 = no cap")
    calls_today: int
    chat_model: str
    vision_model: str
    embedding_model: str
    provider: str = Field(description="The API host the models are called through")
    days: list[UsageRow]
    cost_today_usd: float | None = Field(None, description="Estimated cost today; null when no model is priced")
    cost_period_usd: float | None = Field(None, description="Estimated cost over the days shown")

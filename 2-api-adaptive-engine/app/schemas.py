from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class VideoSummary(BaseModel):
    video_id: str
    slot_number: int = Field(ge=1, le=4)
    title: str
    hls_url: str
    duration_sec: float = 55.0
    captions_url: str | None = None


class TopicNodeResponse(BaseModel):
    slug: str
    title: str
    level_tier: int
    target_time_sec: int
    display_order: int
    prereqs: list[str]
    status: Literal["LOCKED", "IN_PROGRESS", "MASTERED"]
    elo_rating: float
    avg_speed_ratio: float
    accuracy_ema: float
    attempts_count: int
    videos: list[VideoSummary]


class RoadmapResponse(BaseModel):
    user_id: str
    active_topic_slug: str
    mastered_count: int
    total_topics: int
    topics: list[TopicNodeResponse]


class NextQuizRequest(BaseModel):
    user_id: str
    topic_slug: str
    limit: int | None = Field(default=None, ge=1, le=10)


class QuestionPayload(BaseModel):
    question_id: str
    topic_slug: str
    archetype: Literal["FOUNDATION", "DRILL", "TRAP", "HYBRID"]
    question_latex: str
    options_json: dict[str, str]
    elo_difficulty: float
    target_time_sec: int


class AdaptiveStatePayload(BaseModel):
    user_state: str
    recommended_count: int
    target_archetype: str
    inject_video_slot: int | None
    require_solution_review_sec: int
    unlock_eligible: bool
    reason: str


class NextQuizResponse(BaseModel):
    topic_slug: str
    adaptive: AdaptiveStatePayload
    questions: list[QuestionPayload]


class SubmitQuizRequest(BaseModel):
    user_id: str
    topic_slug: str
    question_id: str
    selected_option: Literal["A", "B", "C", "D"]
    time_to_first_tap_ms: int = Field(ge=0)
    total_solve_time_ms: int = Field(ge=0)
    option_switches: int = Field(default=0, ge=0)
    hint_used: bool = False


class SubmitQuizResponse(BaseModel):
    is_correct: bool
    correct_option: str
    solution_latex: str
    shortcut_latex: str
    user_elo_before: float
    user_elo_after: float
    question_elo_after: float
    speed_ratio: float
    actual_score: float
    topic_status: str
    newly_unlocked_topics: list[str]
    adaptive: AdaptiveStatePayload


class FeedItem(BaseModel):
    card_id: str
    card_type: Literal["VIDEO", "QUIZ", "SHORTCUT_VIDEO", "SPEED_CHECK", "NATIVE_AD"]
    bucket: Literal["ROADMAP", "SPACED_REPETITION", "REMEDIATION", "PREFERENCE", "MONETIZATION"]
    topic_slug: str
    payload: dict[str, Any]


class DailyFeedResponse(BaseModel):
    user_id: str
    generated_at: str
    source: Literal["redis_cache", "realtime_computed"]
    mix_breakdown: dict[str, int]
    items: list[FeedItem]


class TelemetryMetrics(BaseModel):
    is_correct: bool | None = None
    solve_time_ms: int | None = None
    target_time_ms: int | None = None
    hint_used: bool | None = None
    video_watch_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    time_to_first_tap_ms: int | None = None
    option_switches: int | None = None


class TelemetryEvent(BaseModel):
    event_id: str
    user_id: str
    event_type: Literal["QUESTION_ATTEMPTED", "VIDEO_WATCHED", "SOLUTION_VIEWED", "FEED_SKIPPED"]
    topic_id: str
    entity_id: str
    metrics: TelemetryMetrics
    timestamp: datetime


class TelemetryIngestResponse(BaseModel):
    accepted: int
    stream_key: str
    backend: Literal["redis_stream", "in_memory"]

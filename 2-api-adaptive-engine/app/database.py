"""
Unified data store supporting PostgreSQL + Redis in production and a zero-dependency
in-memory store for fast local development and unit testing.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Allow importing seed curriculum cleanly
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from db.seed_curriculum import CURRICULUM_TOPICS, SEED_QUESTIONS, VIDEO_SLOT_TITLES

from app.config import settings
from app.roadmap.dag import reconcile_topic_statuses


class InMemoryStore:
    def __init__(self) -> None:
        self.topics: list[dict[str, Any]] = [dict(t) for t in CURRICULUM_TOPICS]
        self.topics_by_slug: dict[str, dict[str, Any]] = {t["slug"]: t for t in self.topics}
        self.questions: dict[str, dict[str, Any]] = {
            q["question_id"]: dict(q, status="ACTIVE") for q in SEED_QUESTIONS
        }
        self.videos_by_topic: dict[str, list[dict[str, Any]]] = {}
        for t in self.topics:
            slug = t["slug"]
            self.videos_by_topic[slug] = [
                {
                    "video_id": f"vid-{slug}-{slot}",
                    "slot_number": slot,
                    "title": f"{t['title']} — {VIDEO_SLOT_TITLES[slot]}",
                    "hls_url": f"https://cdn.mathsai.local/videos/{slug}/slot-{slot}/master.m3u8",
                    "duration_sec": 55.0,
                    "captions_url": f"https://cdn.mathsai.local/videos/{slug}/slot-{slot}/captions.vtt",
                }
                for slot in range(1, 5)
            ]

        self.user_states: dict[str, dict[str, dict[str, Any]]] = {}
        self.seen_sets: dict[str, set[str]] = {}
        self.telemetry_stream: list[dict[str, Any]] = []
        self.daily_feed_cache: dict[str, dict[str, Any]] = {}

        # Optional Redis client (connected lazily if DEV_IN_MEMORY=false)
        self.redis_client: Any = None
        if not settings.dev_in_memory:
            try:
                import redis

                self.redis_client = redis.from_url(settings.redis_url, decode_responses=True)
                self.redis_client.ping()
            except Exception:
                self.redis_client = None

    def get_user_topic_states(self, user_id: str) -> dict[str, dict[str, Any]]:
        if user_id not in self.user_states:
            states: dict[str, dict[str, Any]] = {}
            for t in self.topics:
                slug = t["slug"]
                states[slug] = {
                    "status": "IN_PROGRESS" if not t["prereqs"] else "LOCKED",
                    "elo_rating": 1000.0,
                    "avg_speed_ratio": 1.35,
                    "accuracy_ema": 0.72 if not t["prereqs"] else 0.0,
                    "attempts_count": 0,
                    "next_review_at": None,
                }
            reconcile_topic_statuses(self.topics, states)
            self.user_states[user_id] = states
        return self.user_states[user_id]

    def get_seen_set(self, user_id: str) -> set[str]:
        if self.redis_client is not None:
            key = f"{settings.seen_set_key_prefix}:{user_id}"
            return set(self.redis_client.smembers(key))
        return self.seen_sets.setdefault(user_id, set())

    def mark_seen(self, user_id: str, question_id: str) -> None:
        if self.redis_client is not None:
            key = f"{settings.seen_set_key_prefix}:{user_id}"
            self.redis_client.sadd(key, question_id)
        else:
            self.seen_sets.setdefault(user_id, set()).add(question_id)

    def push_telemetry(self, event: dict[str, Any]) -> str:
        if self.redis_client is not None:
            self.redis_client.xadd(
                settings.telemetry_stream_key,
                {"payload": json.dumps(event, default=str)},
                maxlen=100_000,
                approximate=True,
            )
            return "redis_stream"
        self.telemetry_stream.append(event)
        return "in_memory"

    def get_cached_feed(self, user_id: str) -> dict[str, Any] | None:
        if self.redis_client is not None:
            raw = self.redis_client.get(f"{settings.daily_feed_key_prefix}:{user_id}")
            if raw:
                return json.loads(raw)
        return self.daily_feed_cache.get(user_id)


store = InMemoryStore()

"""
Unified data store supporting live PostgreSQL (pgvector) + Redis 7 in production
(DEV_IN_MEMORY=false) and a zero-dependency in-memory store for fast local dev & unit tests.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from db.seed_curriculum import CURRICULUM_TOPICS, SEED_QUESTIONS, VIDEO_SLOT_TITLES

from app.config import settings
from app.roadmap.dag import reconcile_topic_statuses

logger = logging.getLogger(__name__)


def stable_uuid(kind: str, raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        return uuid.uuid5(uuid.NAMESPACE_URL, f"mathsai:{kind}:{raw}")


class DataStore:
    def __init__(self) -> None:
        self.db_backend: str = "in_memory"
        self.redis_client: Any = None
        self._pg_conn_url: str | None = None
        self._topic_uuid_by_slug: dict[str, uuid.UUID] = {}
        self._topic_slug_by_uuid: dict[uuid.UUID, str] = {}

        # Load starter catalog into memory (replaced from Postgres when DEV_IN_MEMORY=false)
        cdn_base = os.getenv("CDN_BASE_URL", "https://cdn.mathsai.local").rstrip("/")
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
                    "hls_url": f"{cdn_base}/videos/{slug}/slot-{slot}/master.m3u8",
                    "duration_sec": 55.0,
                    "captions_url": f"{cdn_base}/videos/{slug}/slot-{slot}/captions.vtt",
                }
                for slot in range(1, 5)
            ]

        self.user_states: dict[str, dict[str, dict[str, Any]]] = {}
        self.seen_sets: dict[str, set[str]] = {}
        self.telemetry_stream: list[dict[str, Any]] = []
        self.daily_feed_cache: dict[str, dict[str, Any]] = {}

        if not settings.dev_in_memory:
            self._connect_redis()
            self._connect_postgres()

    def _connect_redis(self) -> None:
        try:
            import redis

            client = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=3)
            client.ping()
            self.redis_client = client
            logger.info("Connected to Redis at %s", settings.redis_url)
        except Exception as exc:
            logger.warning("Redis connection failed (%s); falling back to in-memory cache.", exc)
            self.redis_client = None

    def _connect_postgres(self) -> None:
        try:
            import psycopg

            with psycopg.connect(settings.database_url, connect_timeout=4) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
            self._pg_conn_url = settings.database_url
            self.db_backend = "postgres"
            self.reload_catalog_from_postgres()
            logger.info("Connected to PostgreSQL (%d topics, %d questions)", len(self.topics), len(self.questions))
        except Exception as exc:
            logger.warning("PostgreSQL connection failed (%s); falling back to in-memory store.", exc)
            self._pg_conn_url = None
            self.db_backend = "in_memory"

    def reload_catalog_from_postgres(self) -> None:
        if not self._pg_conn_url:
            return
        import psycopg

        with psycopg.connect(self._pg_conn_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT topic_id, slug, title, level_tier, target_time_sec, display_order "
                    "FROM topics ORDER BY display_order ASC"
                )
                topic_rows = cur.fetchall()
                if not topic_rows:
                    logger.warning("Postgres topics table is empty; keeping seed catalog in memory until seeded.")
                    return

                self._topic_uuid_by_slug.clear()
                self._topic_slug_by_uuid.clear()
                loaded_topics: list[dict[str, Any]] = []
                for tid, slug, title, tier, target_sec, disp in topic_rows:
                    self._topic_uuid_by_slug[slug] = tid
                    self._topic_slug_by_uuid[tid] = slug
                    loaded_topics.append({
                        "slug": slug,
                        "title": title,
                        "level_tier": tier,
                        "target_time_sec": target_sec,
                        "display_order": disp,
                        "prereqs": [],
                    })

                by_slug = {t["slug"]: t for t in loaded_topics}
                cur.execute("SELECT topic_id, prereq_topic_id FROM topic_prerequisites")
                for tid, pid in cur.fetchall():
                    t_slug = self._topic_slug_by_uuid.get(tid)
                    p_slug = self._topic_slug_by_uuid.get(pid)
                    if t_slug and p_slug:
                        by_slug[t_slug]["prereqs"].append(p_slug)

                self.topics = loaded_topics
                self.topics_by_slug = by_slug

                # Load active videos
                cur.execute(
                    "SELECT video_id, topic_id, slot_number, title, hls_url, duration_sec, captions_url "
                    "FROM videos WHERE status = 'ACTIVE' ORDER BY slot_number ASC"
                )
                vids: dict[str, list[dict[str, Any]]] = {t["slug"]: [] for t in loaded_topics}
                for vid, tid, slot, title, hls_url, dur, cap_url in cur.fetchall():
                    t_slug = self._topic_slug_by_uuid.get(tid)
                    if t_slug:
                        vids[t_slug].append({
                            "video_id": str(vid),
                            "slot_number": slot,
                            "title": title,
                            "hls_url": hls_url,
                            "duration_sec": float(dur),
                            "captions_url": cap_url,
                        })
                self.videos_by_topic = vids

                # Load active questions
                cur.execute(
                    "SELECT question_id, topic_id, archetype, question_latex, options_json, "
                    "correct_option, solution_latex, shortcut_latex, sympy_code, "
                    "elo_difficulty, target_time_sec, status "
                    "FROM questions WHERE status = 'ACTIVE'"
                )
                loaded_qs: dict[str, dict[str, Any]] = {}
                for (qid, tid, arch, qlatex, opts, corr, sol, sc, sym, elo, tsec, status) in cur.fetchall():
                    t_slug = self._topic_slug_by_uuid.get(tid)
                    if not t_slug:
                        continue
                    qid_str = str(qid)
                    loaded_qs[qid_str] = {
                        "question_id": qid_str,
                        "topic_slug": t_slug,
                        "archetype": arch,
                        "question_latex": qlatex,
                        "options_json": opts if isinstance(opts, dict) else json.loads(opts),
                        "correct_option": corr,
                        "solution_latex": sol,
                        "shortcut_latex": sc,
                        "sympy_code": sym,
                        "elo_difficulty": float(elo),
                        "target_time_sec": int(tsec),
                        "status": status,
                    }
                if loaded_qs:
                    self.questions = loaded_qs

    def get_user_topic_states(self, user_id: str) -> dict[str, dict[str, Any]]:
        if self._pg_conn_url and self._topic_uuid_by_slug:
            import psycopg

            uid = stable_uuid("user", user_id)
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
            with psycopg.connect(self._pg_conn_url) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT topic_id, status, elo_rating, avg_speed_ratio, accuracy_ema, "
                        "attempts_count, next_review_at FROM user_topic_state WHERE user_id = %s",
                        (uid,),
                    )
                    for tid, status, elo, spd, acc, cnt, nrev in cur.fetchall():
                        slug = self._topic_slug_by_uuid.get(tid)
                        if slug:
                            states[slug] = {
                                "status": status,
                                "elo_rating": float(elo),
                                "avg_speed_ratio": float(spd),
                                "accuracy_ema": float(acc),
                                "attempts_count": int(cnt),
                                "next_review_at": nrev.isoformat() if nrev else None,
                            }
            reconcile_topic_statuses(self.topics, states)
            return states

        if user_id not in self.user_states:
            states = {}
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

    def save_user_topic_states(self, user_id: str, states: dict[str, dict[str, Any]], changed_slugs: set[str]) -> None:
        if not self._pg_conn_url or not self._topic_uuid_by_slug:
            return
        import psycopg

        uid = stable_uuid("user", user_id)
        with psycopg.connect(self._pg_conn_url) as conn:
            with conn.cursor() as cur:
                for slug in changed_slugs:
                    tid = self._topic_uuid_by_slug.get(slug)
                    if not tid:
                        continue
                    st = states[slug]
                    cur.execute(
                        """
                        INSERT INTO user_topic_state (
                            user_id, topic_id, status, elo_rating, avg_speed_ratio,
                            accuracy_ema, attempts_count
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (user_id, topic_id) DO UPDATE SET
                            status = EXCLUDED.status,
                            elo_rating = EXCLUDED.elo_rating,
                            avg_speed_ratio = EXCLUDED.avg_speed_ratio,
                            accuracy_ema = EXCLUDED.accuracy_ema,
                            attempts_count = EXCLUDED.attempts_count
                        """,
                        (
                            uid,
                            tid,
                            st["status"],
                            st["elo_rating"],
                            st["avg_speed_ratio"],
                            st["accuracy_ema"],
                            st["attempts_count"],
                        ),
                    )
            conn.commit()

    def save_question_elo(self, question_id: str, new_elo: float) -> None:
        if not self._pg_conn_url:
            return
        import psycopg

        qid = stable_uuid("question", question_id)
        with psycopg.connect(self._pg_conn_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE questions SET elo_difficulty = %s WHERE question_id = %s",
                    (new_elo, qid),
                )
            conn.commit()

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


store = DataStore()

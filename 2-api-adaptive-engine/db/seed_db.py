"""
Idempotent PostgreSQL seeder for System 2 (21 DAG topics, prerequisites, 84 videos, verified questions).
Safe to run repeatedly on container boot or deploy.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db.seed_curriculum import CURRICULUM_TOPICS, SEED_QUESTIONS, VIDEO_SLOT_TITLES


def stable_uuid(kind: str, raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        return uuid.uuid5(uuid.NAMESPACE_URL, f"mathsai:{kind}:{raw}")


def seed_postgres(database_url: str, cdn_base_url: str = "") -> dict[str, int]:
    import psycopg

    base = (cdn_base_url or os.getenv("CDN_BASE_URL", "https://cdn.mathsai.local")).rstrip("/")
    topic_uuid_by_slug: dict[str, uuid.UUID] = {}
    counts = {"topics": 0, "prereqs": 0, "videos": 0, "questions": 0}

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            # 1. Seed topics
            for t in CURRICULUM_TOPICS:
                tid = stable_uuid("topic", t["slug"])
                topic_uuid_by_slug[t["slug"]] = tid
                cur.execute(
                    """
                    INSERT INTO topics (topic_id, slug, title, level_tier, target_time_sec, display_order)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (slug) DO UPDATE SET
                        title = EXCLUDED.title,
                        level_tier = EXCLUDED.level_tier,
                        target_time_sec = EXCLUDED.target_time_sec,
                        display_order = EXCLUDED.display_order
                    RETURNING topic_id
                    """,
                    (tid, t["slug"], t["title"], t["level_tier"], t["target_time_sec"], t["display_order"]),
                )
                row = cur.fetchone()
                if row:
                    topic_uuid_by_slug[t["slug"]] = row[0]
                counts["topics"] += 1

            # 2. Seed DAG prerequisite edges
            for t in CURRICULUM_TOPICS:
                tid = topic_uuid_by_slug[t["slug"]]
                for prereq_slug in t.get("prereqs", []):
                    pid = topic_uuid_by_slug[prereq_slug]
                    cur.execute(
                        """
                        INSERT INTO topic_prerequisites (topic_id, prereq_topic_id, weight)
                        VALUES (%s, %s, 1.0)
                        ON CONFLICT (topic_id, prereq_topic_id) DO NOTHING
                        """,
                        (tid, pid),
                    )
                    counts["prereqs"] += 1

            # 3. Seed 4 video slots per topic
            for t in CURRICULUM_TOPICS:
                slug = t["slug"]
                tid = topic_uuid_by_slug[slug]
                for slot in range(1, 5):
                    vid = stable_uuid("video", f"vid-{slug}-{slot}")
                    cur.execute(
                        """
                        INSERT INTO videos (
                            video_id, topic_id, slot_number, title, hls_url, captions_url,
                            duration_sec, script_text, status
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, 55.0, %s, 'ACTIVE')
                        ON CONFLICT (video_id) DO UPDATE SET
                            title = EXCLUDED.title,
                            hls_url = EXCLUDED.hls_url,
                            captions_url = EXCLUDED.captions_url
                        """,
                        (
                            vid,
                            tid,
                            slot,
                            f"{t['title']} — {VIDEO_SLOT_TITLES[slot]}",
                            f"{base}/videos/{slug}/slot-{slot}/master.m3u8",
                            f"{base}/videos/{slug}/slot-{slot}/captions.vtt",
                            f"1-minute {VIDEO_SLOT_TITLES[slot]} micro-lesson for {t['title']}.",
                        ),
                    )
                    counts["videos"] += 1

            # 4. Seed verified starter questions
            for q in SEED_QUESTIONS:
                qid = stable_uuid("question", q["question_id"])
                tid = topic_uuid_by_slug[q["topic_slug"]]
                cur.execute(
                    """
                    INSERT INTO questions (
                        question_id, topic_id, archetype, question_latex, options_json,
                        correct_option, solution_latex, shortcut_latex, sympy_code,
                        elo_difficulty, target_time_sec, status
                    )
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, 'ACTIVE')
                    ON CONFLICT (question_id) DO UPDATE SET
                        question_latex = EXCLUDED.question_latex,
                        options_json = EXCLUDED.options_json,
                        solution_latex = EXCLUDED.solution_latex,
                        shortcut_latex = EXCLUDED.shortcut_latex
                    """,
                    (
                        qid,
                        tid,
                        q["archetype"],
                        q["question_latex"],
                        json.dumps(q["options_json"]),
                        q["correct_option"],
                        q["solution_latex"],
                        q["shortcut_latex"],
                        q["sympy_code"],
                        q["elo_difficulty"],
                        q["target_time_sec"],
                    ),
                )
                counts["questions"] += 1

        conn.commit()
    return counts


if __name__ == "__main__":
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print("DATABASE_URL is required", file=sys.stderr)
        sys.exit(1)
    result = seed_postgres(db_url)
    print(f"Seeded PostgreSQL successfully: {result}")

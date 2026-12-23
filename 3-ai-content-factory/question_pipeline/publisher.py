"""Stage 5: Catalog Publishing (Section 5.1 & 5.2) — with real PostgreSQL persistence."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from question_pipeline.llm_generator import GeneratedQuestionCandidate


def stable_uuid(kind: str, raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        return uuid.uuid5(uuid.NAMESPACE_URL, f"mathsai:{kind}:{raw}")


def build_published_record(
    candidate: GeneratedQuestionCandidate,
    embedding: list[float],
    target_time_sec: int = 45,
) -> dict[str, Any]:
    return {
        "question_id": str(uuid.uuid4()),
        "topic_slug": candidate.topic_slug,
        "archetype": candidate.archetype,
        "question_latex": candidate.question_latex,
        "options_json": candidate.options_json,
        "correct_option": candidate.correct_option,
        "solution_latex": candidate.solution_latex,
        "shortcut_latex": candidate.shortcut_latex,
        "sympy_code": candidate.sympy_verification_code,
        "elo_difficulty": float(candidate.elo_bucket),
        "target_time_sec": target_time_sec,
        "embedding": embedding,
        "embedding_dim": len(embedding),
        "status": "ACTIVE",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def save_records_to_postgres(records: list[dict[str, Any]], database_url: str | None = None) -> int:
    """Inserts verified question records (and 1024-dim embeddings when present) into PostgreSQL."""
    db_url = database_url or os.getenv("DATABASE_URL", "")
    if not db_url or not records:
        return 0
    import psycopg

    inserted = 0
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            for rec in records:
                cur.execute("SELECT topic_id FROM topics WHERE slug = %s", (rec["topic_slug"],))
                row = cur.fetchone()
                if not row:
                    continue
                tid = row[0]
                emb = rec.get("embedding")
                emb_sql = None
                if isinstance(emb, list) and len(emb) == 1024:
                    emb_sql = "[" + ",".join(f"{float(x):.6f}" for x in emb) + "]"

                cur.execute(
                    """
                    INSERT INTO questions (
                        question_id, topic_id, archetype, question_latex, options_json,
                        correct_option, solution_latex, shortcut_latex, sympy_code,
                        elo_difficulty, target_time_sec, embedding, status
                    )
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s::vector, 'ACTIVE')
                    ON CONFLICT (question_id) DO NOTHING
                    """,
                    (
                        stable_uuid("question", rec["question_id"]),
                        tid,
                        rec["archetype"],
                        rec["question_latex"],
                        json.dumps(rec["options_json"]),
                        rec["correct_option"],
                        rec["solution_latex"],
                        rec["shortcut_latex"],
                        rec["sympy_code"],
                        float(rec["elo_difficulty"]),
                        int(rec["target_time_sec"]),
                        emb_sql,
                    ),
                )
                inserted += cur.rowcount
        conn.commit()
    return inserted

"""CLI entrypoint for System 3: Background AI Content Factory."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from question_pipeline.pipeline import run_question_pipeline
from question_pipeline.publisher import save_records_to_postgres
from video_pipeline.pipeline import run_video_pipeline


def _load_existing_questions_from_pg(db_url: str) -> dict[str, list[str]]:
    import psycopg

    existing: dict[str, list[str]] = {}
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT t.slug, q.question_latex FROM questions q "
                "JOIN topics t ON t.topic_id = q.topic_id WHERE q.status = 'ACTIVE'"
            )
            for slug, qlatex in cur.fetchall():
                existing.setdefault(slug, []).append(qlatex)
    return existing


def _load_inventory_gaps_from_pg(db_url: str, max_gaps: int = 5) -> list[dict[str, Any]]:
    import psycopg

    rows: list[dict[str, Any]] = []
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.slug, arch.archetype, 1000 AS elo_bucket,
                       COUNT(q.question_id) AS active_count, 0.30 AS failure_rate
                FROM topics t
                CROSS JOIN (VALUES ('FOUNDATION'), ('DRILL'), ('TRAP')) AS arch(archetype)
                LEFT JOIN questions q
                  ON q.topic_id = t.topic_id AND q.archetype = arch.archetype AND q.status = 'ACTIVE'
                WHERE t.level_tier = 1
                GROUP BY t.slug, t.display_order, arch.archetype
                ORDER BY COUNT(q.question_id) ASC, t.display_order ASC
                LIMIT %s
                """,
                (max_gaps,),
            )
            for slug, arch, elo, cnt, fail in cur.fetchall():
                rows.append({
                    "topic_slug": slug,
                    "archetype": arch,
                    "elo_bucket": int(elo),
                    "active_count": int(cnt),
                    "failure_rate": float(fail),
                })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Competitive Math AI Content Factory jobs")
    parser.add_argument("--job", choices=["questions", "videos", "all"], default="all")
    parser.add_argument("--dry-run", action="store_true", default=False)
    parser.add_argument("--max-gaps", type=int, default=3)
    parser.add_argument("--max-per-gap", type=int, default=2)
    args = parser.parse_args()

    db_url = os.getenv("DATABASE_URL", "")
    persist = bool(db_url) and not args.dry_run
    summary: dict[str, Any] = {"mode": "dry_run" if args.dry_run else "live", "persisted_to_pg": 0}

    if args.job in ("questions", "all"):
        if persist:
            inventory = _load_inventory_gaps_from_pg(db_url, max_gaps=args.max_gaps)
            existing = _load_existing_questions_from_pg(db_url)
        else:
            inventory = [
                {"topic_slug": "percentages", "archetype": "DRILL", "elo_bucket": 1000, "active_count": 32, "failure_rate": 0.34},
                {"topic_slug": "time-work", "archetype": "TRAP", "elo_bucket": 1100, "active_count": 55, "failure_rate": 0.51},
                {"topic_slug": "number-system", "archetype": "FOUNDATION", "elo_bucket": 950, "active_count": 20, "failure_rate": 0.25},
            ]
            existing = None

        q_res = run_question_pipeline(inventory, existing_questions_by_topic=existing, max_per_gap=args.max_per_gap)
        if persist and q_res["published"]:
            summary["persisted_to_pg"] = save_records_to_postgres(q_res["published"], db_url)

        # Strip large embedding arrays from printed stdout
        q_res_clean = {
            **q_res,
            "published": [{k: v for k, v in r.items() if k != "embedding"} for r in q_res["published"]],
        }
        summary["questions"] = q_res_clean

    if args.job in ("videos", "all"):
        video_candidates = [
            {"topic_slug": "percentages", "slot_number": 2, "status": "MISSING", "watch_completion": 0.0},
            {"topic_slug": "time-work", "slot_number": 4, "status": "DEPRECATED", "watch_completion": 0.22},
        ]
        summary["videos"] = run_video_pipeline(video_candidates, dry_run=args.dry_run)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

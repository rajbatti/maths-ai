"""CLI entrypoint for System 4: Two-Loop Self-Learning Analytics Engine."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dataclasses import asdict

from analytics.loop1_feed_ranker import build_daily_mix
from analytics.loop2_cohort_learning import (
    optimize_dag_weights,
    recalibrate_questions,
    score_and_prune_videos,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Self-Learning Analytics Engine jobs")
    parser.add_argument("--job", choices=["consumer", "loop1", "loop2", "all"], default="all")
    args = parser.parse_args()

    out: dict = {}
    if args.job in ("loop2", "all"):
        q_recalib = recalibrate_questions([
            {"question_id": "q-pct-trap-9", "elo_difficulty": 1000, "attempts": 240, "correct": 68, "skip_rate": 0.08},
            {"question_id": "q-tw-easy-2", "elo_difficulty": 1100, "attempts": 120, "correct": 90, "skip_rate": 0.02},
        ])
        vid_audit = score_and_prune_videos([
            {"video_id": "vid-percentages-2", "watch_completion": 0.72, "post_quiz_pass_rate": 0.78},
            {"video_id": "vid-time-work-4", "watch_completion": 0.24, "post_quiz_pass_rate": 0.45},
        ])
        dag_weights = optimize_dag_weights([
            {"prereq_topic_slug": "ratio-proportion", "target_topic_slug": "percentages", "days_to_mastery": 3.0},
            {"prereq_topic_slug": "fractions-decimals", "target_topic_slug": "percentages", "days_to_mastery": 6.0},
        ])
        out["loop2_cohort_learning"] = {
            "question_recalibrations": [asdict(r) for r in q_recalib],
            "video_audits": [asdict(v) for v in vid_audit],
            "dag_weights": dag_weights,
        }

    if args.job in ("loop1", "all"):
        now = datetime.now(timezone.utc)
        out["loop1_daily_mix"] = build_daily_mix(
            user_id="usr_demo",
            active_topic_slug="percentages",
            topic_states={
                "number-system": {
                    "status": "MASTERED",
                    "mastered_at": (now - timedelta(days=4)).isoformat(),
                    "fsrs_stability": 3.0,
                    "avg_speed_ratio": 1.1,
                },
                "percentages": {
                    "status": "IN_PROGRESS",
                    "avg_speed_ratio": 1.7,
                },
            },
            user_events=[
                {"event_type": "QUESTION_ATTEMPTED", "metrics": {"is_correct": True}},
                {"event_type": "QUESTION_ATTEMPTED", "metrics": {"is_correct": False}},
            ],
            now=now,
        )

    if args.job == "consumer":
        out["consumer"] = {"status": "ready", "note": "Pass live Redis stream via REDIS_URL to run continuous XREAD loop."}

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

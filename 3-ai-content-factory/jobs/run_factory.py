"""CLI entrypoint for System 3: Background AI Content Factory."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from question_pipeline.pipeline import run_question_pipeline
from video_pipeline.pipeline import run_video_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Competitive Math AI Content Factory jobs")
    parser.add_argument("--job", choices=["questions", "videos", "all"], default="all")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args()

    summary: dict = {}
    if args.job in ("questions", "all"):
        inventory = [
            {"topic_slug": "percentages", "archetype": "DRILL", "elo_bucket": 1000, "active_count": 32, "failure_rate": 0.34},
            {"topic_slug": "time-work", "archetype": "TRAP", "elo_bucket": 1100, "active_count": 55, "failure_rate": 0.51},
            {"topic_slug": "number-system", "archetype": "FOUNDATION", "elo_bucket": 950, "active_count": 20, "failure_rate": 0.25},
        ]
        summary["questions"] = run_question_pipeline(inventory, max_per_gap=2)

    if args.job in ("videos", "all"):
        video_candidates = [
            {"topic_slug": "percentages", "slot_number": 2, "status": "MISSING", "watch_completion": 0.0},
            {"topic_slug": "time-work", "slot_number": 4, "status": "DEPRECATED", "watch_completion": 0.22},
        ]
        summary["videos"] = run_video_pipeline(video_candidates, dry_run=args.dry_run)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

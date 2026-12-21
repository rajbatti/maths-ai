"""Stage 1: Daily Gap Analysis (03:00 AM IST, Section 5.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ContentGap:
    topic_slug: str
    archetype: str
    elo_bucket: int
    existing_count: int
    failure_rate: float
    target_new_questions: int
    reason: str


MIN_UNFATIGUED_QUESTIONS = 50
MAX_FAILURE_RATE = 0.45


def find_content_gaps(inventory_rows: list[dict[str, Any]]) -> list[ContentGap]:
    """
    Identifies (topic_id, archetype, elo_bucket) combinations with:
      - fewer than 50 un-fatigued active questions, OR
      - yesterday's user failure rate > 45%.
    """
    gaps: list[ContentGap] = []
    for row in inventory_rows:
        count = int(row.get("active_count", 0))
        fail_rate = float(row.get("failure_rate", 0.0))
        low_supply = count < MIN_UNFATIGUED_QUESTIONS
        high_failure = fail_rate > MAX_FAILURE_RATE
        if not (low_supply or high_failure):
            continue
        reasons = []
        if low_supply:
            reasons.append(f"active_count={count}<{MIN_UNFATIGUED_QUESTIONS}")
        if high_failure:
            reasons.append(f"failure_rate={fail_rate:.2%}>{MAX_FAILURE_RATE:.0%}")
        needed = max(5, min(25, MIN_UNFATIGUED_QUESTIONS - count if low_supply else 10))
        gaps.append(
            ContentGap(
                topic_slug=row["topic_slug"],
                archetype=row["archetype"],
                elo_bucket=int(row.get("elo_bucket", 1000)),
                existing_count=count,
                failure_rate=fail_rate,
                target_new_questions=needed,
                reason="; ".join(reasons),
            )
        )
    return sorted(gaps, key=lambda g: (-g.failure_rate, g.existing_count))

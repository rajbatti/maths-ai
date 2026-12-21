"""
FSRS Spaced Repetition Scheduler (Technical Design Document Section 7.2).
Schedules 1-question 'Speed Checks' from topics mastered 3, 7, or 21 days ago
right before the user's memory decay curve drops below 85% retrievability.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

RETENTION_TARGET = 0.85
STANDARD_INTERVALS_DAYS = (3, 7, 21)


@dataclass(frozen=True)
class FSRSReviewState:
    topic_slug: str
    stability_days: float
    difficulty: float
    elapsed_days: float
    retrievability: float
    next_interval_days: int
    next_review_at: str
    is_due: bool


def compute_retrievability(elapsed_days: float, stability_days: float) -> float:
    """Power-law forgetting curve approximation matching FSRS behavior."""
    s = max(stability_days, 0.5)
    t = max(elapsed_days, 0.0)
    return round(math.pow(1.0 + t / (9.0 * s), -1.0), 4)


def next_review_from_interval(now: datetime, interval_days: int) -> str:
    return (now + timedelta(days=interval_days)).isoformat()


def schedule_next_review(
    topic_slug: str,
    last_reviewed_at: datetime,
    current_stability_days: float = 3.0,
    difficulty: float = 5.0,
    last_recall_success: bool | None = None,
    now: datetime | None = None,
) -> FSRSReviewState:
    ref = now or datetime.now(timezone.utc)
    elapsed = max(0.0, (ref - last_reviewed_at).total_seconds() / 86400.0)
    retrievability = compute_retrievability(elapsed, current_stability_days)

    new_stability = current_stability_days
    if last_recall_success is True:
        # Advance across 3 -> 7 -> 21 day ladder
        if current_stability_days < 5.0:
            new_stability = 7.0
        elif current_stability_days < 14.0:
            new_stability = 21.0
        else:
            new_stability = round(current_stability_days * 1.6, 1)
    elif last_recall_success is False:
        new_stability = 3.0

    # Pick closest standard review day at or before 85% decay threshold
    if new_stability <= 4.0:
        interval = 3
    elif new_stability <= 10.0:
        interval = 7
    else:
        interval = 21

    is_due = retrievability <= RETENTION_TARGET or elapsed >= interval
    return FSRSReviewState(
        topic_slug=topic_slug,
        stability_days=round(new_stability, 2),
        difficulty=difficulty,
        elapsed_days=round(elapsed, 2),
        retrievability=retrievability,
        next_interval_days=interval,
        next_review_at=next_review_from_interval(ref, interval),
        is_due=is_due,
    )

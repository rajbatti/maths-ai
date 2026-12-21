"""Step 1: Priority Queue Selection (03:30 AM IST, Section 6.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VideoJob:
    topic_slug: str
    slot_number: int  # 1: Concept, 2: Shortcut, 3: Solved Foundation, 4: Solved Trap
    reason: str
    priority_score: float


def select_video_jobs(candidates: list[dict[str, Any]], max_jobs: int = 10) -> list[VideoJob]:
    """Pulls the top 5-10 subtopics missing roadmap videos or flagged for replacement."""
    jobs: list[VideoJob] = []
    for c in candidates:
        status = c.get("status", "MISSING")
        watch_pct = float(c.get("watch_completion", 0.0))
        if status == "MISSING":
            score = 100.0
            reason = "Missing roadmap video slot"
        elif status == "DEPRECATED":
            score = 90.0 + (1.0 - watch_pct) * 10.0
            reason = f"Flagged underperforming video (watch={watch_pct:.0%})"
        else:
            continue
        jobs.append(
            VideoJob(
                topic_slug=c["topic_slug"],
                slot_number=int(c.get("slot_number", 1)),
                reason=reason,
                priority_score=round(score, 2),
            )
        )
    jobs.sort(key=lambda j: -j.priority_score)
    return jobs[:max_jobs]

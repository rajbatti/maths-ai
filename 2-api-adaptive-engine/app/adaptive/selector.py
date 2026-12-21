"""
Real-Time Question Selection Query (Technical Design Document Section 4.3).
Keeps users in the Zone of Proximal Development (~70-75% success probability)
using Elo window [R_u - 50, R_u + 100] and excluding Redis seen-set IDs.
"""

from __future__ import annotations

from typing import Any


def select_next_questions(
    questions: list[dict[str, Any]],
    topic_slug: str,
    user_elo: float,
    target_archetype: str,
    seen_ids: set[str],
    limit: int = 1,
    elo_offset: float = 0.0,
) -> list[dict[str, Any]]:
    """
    Filters verified ACTIVE questions in strict priority order:
      1. Exact topic + archetype + unseen + within ZPD window [target-50, target+100]
      2. Exact topic + unseen + within wider ZPD window [target-150, target+200]
      3. Exact topic + unseen (any archetype/difficulty)
      4. Fallback allowing seen questions for small dev catalogs
    """
    target_elo = user_elo + elo_offset
    lo, hi = target_elo - 50.0, target_elo + 100.0

    active_topic = [
        q for q in questions
        if q.get("status", "ACTIVE") == "ACTIVE" and q["topic_slug"] == topic_slug
    ]
    unseen_topic = [q for q in active_topic if q["question_id"] not in seen_ids]

    tier1 = [
        q for q in unseen_topic
        if q["archetype"] == target_archetype and lo <= q["elo_difficulty"] <= hi
    ]
    tier2 = [
        q for q in unseen_topic
        if (target_elo - 150.0) <= q["elo_difficulty"] <= (target_elo + 200.0)
    ]

    picked: list[dict[str, Any]] = []
    used: set[str] = set()

    for pool in (tier1, tier2, unseen_topic, active_topic):
        sorted_pool = sorted(
            pool,
            key=lambda q: (0 if q["archetype"] == target_archetype else 1, abs(q["elo_difficulty"] - target_elo)),
        )
        for q in sorted_pool:
            if q["question_id"] in used:
                continue
            picked.append(q)
            used.add(q["question_id"])
            if len(picked) >= limit:
                return picked

    return picked

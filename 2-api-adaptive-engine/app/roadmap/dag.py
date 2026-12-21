"""
Sequential Roadmap DAG Engine (Technical Design Document Section 3.2).
Gated Mastery Check: A topic unlocks its downstream DAG children only when the user achieves
Mastery >= 80% accuracy AND Speed Ratio <= 1.2x target time across at least 10 questions.
"""

from __future__ import annotations

from typing import Any

MASTERY_MIN_ACCURACY = 0.80
MASTERY_MAX_SPEED_RATIO = 1.20
MASTERY_MIN_ATTEMPTS = 10


def meets_mastery_gate(accuracy_ema: float, avg_speed_ratio: float, attempts_count: int) -> bool:
    return (
        attempts_count >= MASTERY_MIN_ATTEMPTS
        and accuracy_ema >= MASTERY_MIN_ACCURACY
        and avg_speed_ratio <= MASTERY_MAX_SPEED_RATIO
    )


def build_children_map(topics: list[dict[str, Any]]) -> dict[str, list[str]]:
    children: dict[str, list[str]] = {t["slug"]: [] for t in topics}
    for topic in topics:
        for prereq in topic.get("prereqs", []):
            children.setdefault(prereq, []).append(topic["slug"])
    return children


def reconcile_topic_statuses(
    topics: list[dict[str, Any]],
    user_states: dict[str, dict[str, Any]],
) -> list[str]:
    """
    Recomputes topic statuses across the DAG.
    Returns list of newly unlocked topic slugs.
    """
    newly_unlocked: list[str] = []

    for topic in topics:
        slug = topic["slug"]
        state = user_states[slug]
        if state["status"] != "MASTERED" and meets_mastery_gate(
            state["accuracy_ema"], state["avg_speed_ratio"], state["attempts_count"]
        ):
            state["status"] = "MASTERED"

    for topic in topics:
        slug = topic["slug"]
        state = user_states[slug]
        if state["status"] in ("MASTERED", "IN_PROGRESS"):
            continue
        prereqs = topic.get("prereqs", [])
        if not prereqs or all(user_states[p]["status"] == "MASTERED" for p in prereqs):
            state["status"] = "IN_PROGRESS"
            newly_unlocked.append(slug)

    return newly_unlocked


def has_cycle(topics: list[dict[str, Any]]) -> bool:
    """Verifies curriculum graph is a valid Directed Acyclic Graph (DAG)."""
    adj = {t["slug"]: list(t.get("prereqs", [])) for t in topics}
    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for nxt in adj.get(node, []):
            if dfs(nxt):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    return any(dfs(slug) for slug in adj)

"""
Loop 2: Overnight Cohort Self-Learning Engine (02:00 AM IST, Section 7.3).
Three automated cross-user optimization loops:
  1. Auto-Recalibrating Question Difficulty (Elo shift when <35% pass rate across 200+ attempts)
  2. Video Quality Pruning & Replacement (0.4 * watch_rate + 0.6 * post_quiz_pass_rate)
  3. Curriculum DAG Weight Optimization (faster time-to-mastery transition weights)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class QuestionRecalibration:
    question_id: str
    old_elo: float
    new_elo: float
    pass_rate: float
    attempts: int
    action: str


@dataclass(frozen=True)
class VideoAuditResult:
    video_id: str
    effectiveness_score: float
    watch_completion: float
    post_quiz_pass_rate: float
    status: str  # ACTIVE | DEPRECATED
    reason: str


def recalibrate_questions(
    question_stats: list[dict[str, Any]],
    min_attempts: int = 200,
) -> list[QuestionRecalibration]:
    """
    Section 7.3.1:
      - Easy question (Elo <= 1050) with <35% pass rate over 200+ attempts -> shift Elo to 1350+
      - High skip rate (>25%) -> flag for ambiguity review
    """
    updates: list[QuestionRecalibration] = []
    for stat in question_stats:
        qid = stat["question_id"]
        old_elo = float(stat["elo_difficulty"])
        attempts = int(stat.get("attempts", 0))
        correct = int(stat.get("correct", 0))
        skip_rate = float(stat.get("skip_rate", 0.0))

        if attempts < min_attempts:
            continue

        pass_rate = correct / max(attempts, 1)
        if old_elo <= 1050 and pass_rate < 0.35:
            new_elo = max(1350.0, old_elo + 350.0)
            updates.append(
                QuestionRecalibration(qid, old_elo, new_elo, round(pass_rate, 3), attempts, "SHIFT_TO_HARD")
            )
        elif old_elo >= 1350 and pass_rate > 0.85:
            new_elo = max(950.0, old_elo - 250.0)
            updates.append(
                QuestionRecalibration(qid, old_elo, new_elo, round(pass_rate, 3), attempts, "SHIFT_TO_EASY")
            )
        elif skip_rate > 0.25:
            updates.append(
                QuestionRecalibration(qid, old_elo, old_elo, round(pass_rate, 3), attempts, "FLAG_AMBIGUOUS")
            )
    return updates


def score_and_prune_videos(
    video_stats: list[dict[str, Any]],
    baseline_post_quiz_pass: float = 0.65,
) -> list[VideoAuditResult]:
    """
    Section 7.3.2:
      Effectiveness = 0.40 * Watch Completion Rate + 0.60 * Post-Video Quiz Pass Rate.
      If watch_completion < 0.30 OR post_quiz_pass_rate significantly below baseline -> DEPRECATED.
    """
    results: list[VideoAuditResult] = []
    for v in video_stats:
        watch = float(v.get("watch_completion", 0.0))
        pass_rate = float(v.get("post_quiz_pass_rate", 0.0))
        score = round(0.40 * watch + 0.60 * pass_rate, 4)

        reasons: list[str] = []
        if watch < 0.30:
            reasons.append(f"watch_completion={watch:.0%}<30%")
        if pass_rate < (baseline_post_quiz_pass - 0.15):
            reasons.append(f"post_quiz_pass={pass_rate:.0%}<baseline({baseline_post_quiz_pass:.0%})")

        status = "DEPRECATED" if reasons else "ACTIVE"
        results.append(
            VideoAuditResult(
                video_id=v["video_id"],
                effectiveness_score=score,
                watch_completion=watch,
                post_quiz_pass_rate=pass_rate,
                status=status,
                reason="; ".join(reasons) if reasons else "Performing within target range",
            )
        )
    return results


def optimize_dag_weights(
    transition_records: list[dict[str, Any]],
) -> dict[str, dict[str, float]]:
    """
    Section 7.3.3:
    Analyzes cross-user transition matrices: if mastering prerequisite A before topic B
    yields >= 20% faster time-to-mastery than the average path, boost edge weight (A -> B).
    """
    durations_by_target: dict[str, list[float]] = defaultdict(list)
    durations_by_edge: dict[tuple[str, str], list[float]] = defaultdict(list)

    for rec in transition_records:
        prereq = rec["prereq_topic_slug"]
        target = rec["target_topic_slug"]
        days = float(rec["days_to_mastery"])
        durations_by_target[target].append(days)
        durations_by_edge[(prereq, target)].append(days)

    weights: dict[str, dict[str, float]] = defaultdict(dict)
    for (prereq, target), edge_days in durations_by_edge.items():
        edge_avg = sum(edge_days) / len(edge_days)
        target_avg = sum(durations_by_target[target]) / len(durations_by_target[target])
        speedup = (target_avg - edge_avg) / max(target_avg, 0.01)
        if speedup >= 0.20:
            weights[target][prereq] = round(1.0 + min(1.0, speedup), 3)
        elif speedup <= -0.15:
            weights[target][prereq] = round(max(0.5, 1.0 + speedup), 3)
        else:
            weights[target][prereq] = 1.0
    return dict(weights)

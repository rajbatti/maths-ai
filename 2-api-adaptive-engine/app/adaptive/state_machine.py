"""
Dual-Axis User State Machine (Technical Design Document Section 4.1).
Classifies a student into one of 4 states based on rolling Accuracy (M) and Speed Ratio (S).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class UserState(str, Enum):
    STRUGGLING = "STRUGGLING"
    ACCURATE_BUT_SLOW = "ACCURATE_BUT_SLOW"
    FAST_BUT_CARELESS = "FAST_BUT_CARELESS"
    PRO_MASTERY = "PRO_MASTERY"
    BALANCED = "BALANCED"


@dataclass(frozen=True)
class AdaptivePrescription:
    state: UserState
    min_questions: int
    max_questions: int
    recommended_count: int
    target_archetype: str  # FOUNDATION | DRILL | TRAP | HYBRID
    elo_offset: float
    inject_video_slot: int | None
    require_solution_review_sec: int
    unlock_eligible: bool
    reason: str


def evaluate_user_state(accuracy: float, speed_ratio: float) -> AdaptivePrescription:
    """
    Evaluates rolling Accuracy (M in [0, 1]) and Speed Ratio (S = Actual / Target).

    Rules from Section 4.1:
      - Struggling:        M < 0.60                  -> 3-5 Qs, FOUNDATION (Elo - 150) + Concept Video (slot 1)
      - Fast but Careless: M < 0.70 and S < 0.70     -> 6-8 Qs, TRAP + mandatory 5s solution review
      - Accurate but Slow: M >= 0.80 and S > 1.50    -> 8-10 Qs, DRILL + Shortcut/Trick Video (slot 2)
      - Pro / Mastery:     M >= 0.85 and S <= 1.00   -> 3-4 Qs, HYBRID (Elo + 150), unlock eligible
    """
    # Check Fast but Careless before Struggling when speed ratio is very low (< 0.7)
    if accuracy < 0.70 and speed_ratio < 0.70:
        return AdaptivePrescription(
            state=UserState.FAST_BUT_CARELESS,
            min_questions=6,
            max_questions=8,
            recommended_count=7,
            target_archetype="TRAP",
            elo_offset=0.0,
            inject_video_slot=4,
            require_solution_review_sec=5,
            unlock_eligible=False,
            reason="Low accuracy at high speed; serving trap-option questions with mandatory 5s review.",
        )

    if accuracy < 0.60:
        return AdaptivePrescription(
            state=UserState.STRUGGLING,
            min_questions=3,
            max_questions=5,
            recommended_count=4,
            target_archetype="FOUNDATION",
            elo_offset=-150.0,
            inject_video_slot=1,
            require_solution_review_sec=0,
            unlock_eligible=False,
            reason="Accuracy below 60%; shortening loop to scaffolded foundations plus Concept Video.",
        )

    if accuracy >= 0.80 and speed_ratio > 1.50:
        return AdaptivePrescription(
            state=UserState.ACCURATE_BUT_SLOW,
            min_questions=8,
            max_questions=10,
            recommended_count=8,
            target_archetype="DRILL",
            elo_offset=0.0,
            inject_video_slot=2,
            require_solution_review_sec=0,
            unlock_eligible=False,
            reason="High accuracy but slower than 1.5x target time; injecting Shortcut Video and pattern drills.",
        )

    if accuracy >= 0.85 and speed_ratio <= 1.00:
        return AdaptivePrescription(
            state=UserState.PRO_MASTERY,
            min_questions=3,
            max_questions=4,
            recommended_count=4,
            target_archetype="HYBRID",
            elo_offset=150.0,
            inject_video_slot=None,
            require_solution_review_sec=0,
            unlock_eligible=True,
            reason="High accuracy at competitive speed; serving hybrid challenge problems to unlock next DAG node.",
        )

    return AdaptivePrescription(
        state=UserState.BALANCED,
        min_questions=5,
        max_questions=7,
        recommended_count=6,
        target_archetype="DRILL",
        elo_offset=0.0,
        inject_video_slot=None,
        require_solution_review_sec=0,
        unlock_eligible=False,
        reason="Progressing within Zone of Proximal Development.",
    )

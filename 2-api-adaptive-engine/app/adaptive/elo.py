"""
Speed-Weighted Elo Rating Algorithm (Technical Design Document Section 4.2).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EloUpdateResult:
    user_elo_before: float
    user_elo_after: float
    question_elo_before: float
    question_elo_after: float
    expected_score: float
    actual_score: float
    speed_ratio: float


def compute_expected_score(user_elo: float, question_elo: float) -> float:
    """E = 1 / (1 + 10 ** ((R_q - R_u) / 400))"""
    return 1.0 / (1.0 + 10.0 ** ((question_elo - user_elo) / 400.0))


def compute_speed_adjusted_score(is_correct: bool, actual_time_sec: float, target_time_sec: float) -> tuple[float, float]:
    """
    Speed-adjusted actual score (S_actual):
      - Wrong -> 0.0
      - Correct & fast (time <= target_time) -> 1.0
      - Correct & slow (time > target_time) -> decays smoothly down to 0.65
    """
    safe_target = max(target_time_sec, 1.0)
    speed_ratio = max(actual_time_sec, 0.0) / safe_target
    if not is_correct:
        return 0.0, speed_ratio
    if speed_ratio <= 1.0:
        return 1.0, speed_ratio
    s_actual = max(0.65, 1.0 - 0.15 * (speed_ratio - 1.0))
    return s_actual, speed_ratio


def update_speed_weighted_elo(
    user_elo: float,
    question_elo: float,
    is_correct: bool,
    actual_time_sec: float,
    target_time_sec: float,
    is_beginner: bool = True,
    k_question: float = 12.0,
) -> EloUpdateResult:
    """
    Updates user and question Elo ratings using Section 4.2:
      K_u = 32 for beginners, 16 for established users; K_q = 12 for questions
      R_u_new = R_u + K_u * (S_actual - E)
      R_q_new = R_q + K_q * (E - S_actual)
    """
    k_user = 32.0 if is_beginner else 16.0
    expected = compute_expected_score(user_elo, question_elo)
    actual, speed_ratio = compute_speed_adjusted_score(is_correct, actual_time_sec, target_time_sec)

    user_elo_new = round(user_elo + k_user * (actual - expected), 2)
    question_elo_new = round(question_elo + k_question * (expected - actual), 2)

    return EloUpdateResult(
        user_elo_before=round(user_elo, 2),
        user_elo_after=user_elo_new,
        question_elo_before=round(question_elo, 2),
        question_elo_after=question_elo_new,
        expected_score=round(expected, 4),
        actual_score=round(actual, 4),
        speed_ratio=round(speed_ratio, 4),
    )

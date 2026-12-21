"""Stage 5: Catalog Publishing (Section 5.1 & 5.2)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from question_pipeline.llm_generator import GeneratedQuestionCandidate


def build_published_record(
    candidate: GeneratedQuestionCandidate,
    embedding: list[float],
    target_time_sec: int = 45,
) -> dict[str, Any]:
    return {
        "question_id": f"q-ai-{uuid.uuid4().hex[:10]}",
        "topic_slug": candidate.topic_slug,
        "archetype": candidate.archetype,
        "question_latex": candidate.question_latex,
        "options_json": candidate.options_json,
        "correct_option": candidate.correct_option,
        "solution_latex": candidate.solution_latex,
        "shortcut_latex": candidate.shortcut_latex,
        "sympy_code": candidate.sympy_verification_code,
        "elo_difficulty": float(candidate.elo_bucket),
        "target_time_sec": target_time_sec,
        "embedding_dim": len(embedding),
        "status": "ACTIVE",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

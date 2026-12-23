"""Orchestrator for the 5-stage Zero-Hallucination Question Pipeline (Section 5.1)."""

from __future__ import annotations

import os
from typing import Any

from question_pipeline.deduplicator import compute_embedding, is_duplicate
from question_pipeline.gap_analyzer import find_content_gaps
from question_pipeline.llm_generator import generate_candidate
from question_pipeline.publisher import build_published_record
from question_pipeline.sympy_verifier import verify_with_sympy

# Strict default: 0 retries (1 single LLM attempt per question to prevent runaway cost/loops).
# Override via MAX_VERIFY_RETRIES env var only if explicitly desired.
DEFAULT_MAX_VERIFY_RETRIES = 0


def run_question_pipeline(
    inventory_rows: list[dict[str, Any]],
    existing_questions_by_topic: dict[str, list[str]] | None = None,
    max_per_gap: int = 2,
) -> dict[str, Any]:
    max_retries = max(0, int(os.getenv("MAX_VERIFY_RETRIES", str(DEFAULT_MAX_VERIFY_RETRIES))))
    gaps = find_content_gaps(inventory_rows)
    existing_map = existing_questions_by_topic or {}
    emb_cache: dict[str, list[list[float]]] = {
        slug: [compute_embedding(t) for t in texts]
        for slug, texts in existing_map.items()
    }

    published: list[dict[str, Any]] = []
    rejected_verification = 0
    rejected_duplicates = 0

    for gap in gaps:
        count_to_make = min(gap.target_new_questions, max_per_gap)
        for i in range(count_to_make):
            last_error: str | None = None
            verified_candidate = None
            for retry in range(max_retries + 1):
                try:
                    cand = generate_candidate(
                        gap.topic_slug,
                        gap.archetype,
                        gap.elo_bucket,
                        attempt=i + retry,
                        previous_error=last_error,
                    )
                except Exception as exc:
                    from common.llm_router import LLMCallBlockedError

                    if isinstance(exc, LLMCallBlockedError):
                        raise
                    last_error = f"LLM output parse/call error: {str(exc)[:200]}"
                    continue
                vres = verify_with_sympy(cand.sympy_verification_code, cand.expected_answer_value)
                if vres.passed:
                    verified_candidate = cand
                    break
                last_error = vres.error

            if verified_candidate is None:
                rejected_verification += 1
                continue

            dup, _sim, emb = is_duplicate(
                verified_candidate.question_latex,
                emb_cache.get(gap.topic_slug, []),
            )
            if dup:
                rejected_duplicates += 1
                continue

            record = build_published_record(verified_candidate, emb)
            published.append(record)
            emb_cache.setdefault(gap.topic_slug, []).append(emb)

    return {
        "gaps_detected": len(gaps),
        "published_count": len(published),
        "rejected_verification": rejected_verification,
        "rejected_duplicates": rejected_duplicates,
        "max_verify_retries": max_retries,
        "published": published,
    }

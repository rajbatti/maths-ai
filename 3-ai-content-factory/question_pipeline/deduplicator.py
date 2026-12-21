"""
Stage 4: Semantic Deduplication (Section 5.1).
Computes lightweight vector embeddings and rejects questions with cosine similarity > 0.88
against existing questions in the same topic (pgvector-compatible in production).
"""

from __future__ import annotations

import hashlib
import math
import re

SIMILARITY_THRESHOLD = 0.88
EMBEDDING_DIM = 64


def compute_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """
    Deterministic lightweight hashing embedding for local/offline deduplication.
    Replace with text-embedding-3-small / Gemini text-embedding-004 (768-dim) in production.
    """
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    vec = [0.0] * dim
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dim
        sign = 1.0 if digest[2] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def is_duplicate(
    candidate_text: str,
    existing_embeddings: list[list[float]],
    threshold: float = SIMILARITY_THRESHOLD,
) -> tuple[bool, float, list[float]]:
    emb = compute_embedding(candidate_text)
    max_sim = max((cosine_similarity(emb, ex) for ex in existing_embeddings), default=0.0)
    return max_sim > threshold, round(max_sim, 4), emb

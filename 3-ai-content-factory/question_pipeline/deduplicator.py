"""
Stage 4: Semantic Deduplication (Section 5.1).
Supports:
  - OpenRouter embeddings (`EMBEDDING_PROVIDER=openrouter`, default `openai/text-embedding-3-small`, 1024-dim)
  - AWS Bedrock Titan Text Embeddings V2 (`EMBEDDING_PROVIDER=bedrock`, 1024-dim)
  - Local deterministic hashing embeddings (`EMBEDDING_PROVIDER=local`, offline tests/dry-runs)

Matches PostgreSQL pgvector column `VECTOR(1024)`. Single attempt only (no retry loops).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re

SIMILARITY_THRESHOLD = 0.88
EMBEDDING_DIM = 64
TITAN_MODEL_ID = "amazon.titan-embed-text-v2:0"
TITAN_DIM = 1024


def compute_openrouter_embedding(text: str, dimensions: int = TITAN_DIM) -> list[float]:
    """Single-attempt OpenRouter embedding call (dimensions=1024 to match pgvector VECTOR(1024))."""
    import httpx

    from common.llm_router import (
        DEFAULT_OPENROUTER_EMBED_MODEL,
        OPENROUTER_BASE_URL,
        _check_circuit,
        _trip_circuit,
        get_openrouter_api_key,
    )

    _check_circuit()
    api_key = get_openrouter_api_key()
    model = os.getenv("OPENROUTER_EMBEDDING_MODEL", DEFAULT_OPENROUTER_EMBED_MODEL)

    resp = httpx.post(
        f"{OPENROUTER_BASE_URL}/embeddings",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://13-233-22-175.sslip.io",
            "X-Title": "MathsAI Content Factory",
        },
        json={"model": model, "input": text, "dimensions": dimensions},
        timeout=30.0,
    )
    if resp.status_code >= 400:
        err_msg = f"OpenRouter Embeddings HTTP {resp.status_code}: {resp.text[:250]}"
        if resp.status_code in (401, 402, 403, 404, 429):
            _trip_circuit(err_msg)
        raise RuntimeError(err_msg)
    data = resp.json()
    return [float(x) for x in data["data"][0]["embedding"]]


def compute_bedrock_embedding(text: str, dimensions: int = TITAN_DIM, region: str | None = None) -> list[float]:
    """Calls Amazon Bedrock Titan Text Embeddings V2 (supports 256, 512, or 1024 dims)."""
    import boto3
    from botocore.config import Config

    client = boto3.client(
        "bedrock-runtime",
        region_name=region or os.getenv("BEDROCK_REGION", "ap-south-1"),
        config=Config(retries={"max_attempts": 1}),
    )
    resp = client.invoke_model(
        modelId=os.getenv("EMBEDDING_MODEL_ID", TITAN_MODEL_ID),
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": text, "dimensions": dimensions, "normalize": True}),
    )
    payload = json.loads(resp["body"].read())
    return [float(x) for x in payload["embedding"]]


def compute_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Dispatches to OpenRouter, Bedrock Titan V2, or local hashing vector."""
    provider = os.getenv("EMBEDDING_PROVIDER", "local").lower()
    if provider == "openrouter":
        return compute_openrouter_embedding(text, dimensions=TITAN_DIM)
    if provider == "bedrock":
        return compute_bedrock_embedding(text, dimensions=TITAN_DIM)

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

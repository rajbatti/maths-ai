"""
Stage 4: Semantic Deduplication (Section 5.1).
Computes vector embeddings (AWS Bedrock Titan Text Embeddings V2 1024-dim in production,
or deterministic local hashing embeddings for offline dry-runs/tests) and rejects questions
with cosine similarity > 0.88 against existing questions in the same topic.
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


def compute_bedrock_embedding(text: str, dimensions: int = TITAN_DIM, region: str | None = None) -> list[float]:
    """Calls Amazon Bedrock Titan Text Embeddings V2 (supports 256, 512, or 1024 dims)."""
    import boto3

    client = boto3.client("bedrock-runtime", region_name=region or os.getenv("BEDROCK_REGION", "ap-south-1"))
    resp = client.invoke_model(
        modelId=os.getenv("EMBEDDING_MODEL_ID", TITAN_MODEL_ID),
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": text, "dimensions": dimensions, "normalize": True}),
    )
    payload = json.loads(resp["body"].read())
    return [float(x) for x in payload["embedding"]]


def compute_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Uses Bedrock Titan V2 when EMBEDDING_PROVIDER=bedrock, else deterministic local hashing vector."""
    if os.getenv("EMBEDDING_PROVIDER", "local").lower() == "bedrock":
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

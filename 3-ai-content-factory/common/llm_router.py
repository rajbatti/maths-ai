"""
AWS Bedrock LLM Client for System 3 (Background AI Content Factory).
Authenticates via the EC2/Fargate IAM role (zero API keys, billed against AWS credits).

Default models in ap-south-1 (all ACTIVE, zero Claude Sonnet cost):
  - Questions & Narration Scripts: qwen.qwen3-235b-a22b-2507-v1:0 (~$0.26/$1.04 per 1M)
  - Manim 9:16 Python Code:       qwen.qwen3-coder-480b-a35b-v1:0 (~$0.53/$2.12 per 1M)
    (cheaper coder alternative:    qwen.qwen3-coder-30b-a3b-v1:0  ~$0.18/$0.71 per 1M)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable

DEFAULT_BEDROCK_MODEL = "qwen.qwen3-235b-a22b-2507-v1:0"
DEFAULT_BEDROCK_MANIM_MODEL = "qwen.qwen3-coder-480b-a35b-v1:0"


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str  # "bedrock"
    model: str


def _call_bedrock_converse(
    prompt: str,
    system_prompt: str,
    model_id: str,
    region: str,
    timeout_sec: float = 45.0,
) -> str:
    import boto3
    from botocore.config import Config

    client = boto3.client(
        "bedrock-runtime",
        region_name=region,
        config=Config(read_timeout=int(timeout_sec), connect_timeout=10),
    )
    resp = client.converse(
        modelId=model_id,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"temperature": 0.2, "maxTokens": 2048},
    )
    blocks = resp["output"]["message"]["content"]
    return "".join(b.get("text", "") for b in blocks if isinstance(b, dict)).strip()


def generate_with_bedrock(
    prompt: str,
    system_prompt: str,
    model_id: str | None = None,
    bedrock_caller: Callable[..., str] | None = None,
) -> LLMResponse:
    """Invokes Amazon Bedrock Converse API using IAM role credentials."""
    resolved_model = model_id or os.getenv("BEDROCK_MODEL_ID", DEFAULT_BEDROCK_MODEL)
    region = os.getenv("BEDROCK_REGION", os.getenv("AWS_REGION", "ap-south-1"))
    caller = bedrock_caller or _call_bedrock_converse
    text = caller(
        prompt=prompt,
        system_prompt=system_prompt,
        model_id=resolved_model,
        region=region,
    )
    return LLMResponse(text=text, provider="bedrock", model=resolved_model)

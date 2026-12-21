"""
AWS Bedrock LLM Client for System 3 (Background AI Content Factory).
Authenticates via the EC2/Fargate IAM role (zero API keys, billed against AWS credits).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable

DEFAULT_BEDROCK_MODEL = "amazon.nova-lite-v1:0"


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
    timeout_sec: float = 30.0,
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
        inferenceConfig={"temperature": 0.2, "maxTokens": 1800},
    )
    blocks = resp["output"]["message"]["content"]
    return "".join(b.get("text", "") for b in blocks if isinstance(b, dict)).strip()


def generate_with_bedrock(
    prompt: str,
    system_prompt: str,
    bedrock_caller: Callable[..., str] | None = None,
) -> LLMResponse:
    """Invokes Amazon Bedrock Converse API using IAM role credentials."""
    model_id = os.getenv("BEDROCK_MODEL_ID", DEFAULT_BEDROCK_MODEL)
    region = os.getenv("BEDROCK_REGION", os.getenv("AWS_REGION", "ap-south-1"))
    caller = bedrock_caller or _call_bedrock_converse
    text = caller(
        prompt=prompt,
        system_prompt=system_prompt,
        model_id=model_id,
        region=region,
    )
    return LLMResponse(text=text, provider="bedrock", model=model_id)

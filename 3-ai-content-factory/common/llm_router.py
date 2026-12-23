"""
Unified LLM Client for System 3 (Background AI Content Factory).
Supports:
  - OpenRouter (primary when LLM_PROVIDER=openrouter; reads key from AWS Secrets Manager
    `mathsai/openrouter-api-key` or SSM `/mathsai/openrouter_api_key` or env var)
  - AWS Bedrock (when LLM_PROVIDER=bedrock; uses IAM role)

Default OpenRouter models:
  - Questions & Hinglish/EN Scripts: qwen/qwen3-235b-a22b-2507
  - Manim 9:16 Python Code:          qwen/qwen3-coder
  - Embeddings (VECTOR(1024)):       openai/text-embedding-3-small (dimensions=1024)

Strict NO-MULTIPLE-RETRY policy:
  - Every LLM / embedding call executes AT MOST ONCE (no retry loops).
  - An in-process circuit breaker immediately stops further calls in the same run
    after any fatal/limit error (401, 402 insufficient credits, 403, 429, or missing key).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Callable

DEFAULT_BEDROCK_MODEL = "qwen.qwen3-235b-a22b-2507-v1:0"
DEFAULT_BEDROCK_MANIM_MODEL = "qwen.qwen3-coder-480b-a35b-v1:0"

DEFAULT_OPENROUTER_MODEL = "qwen/qwen3-235b-a22b-2507"
DEFAULT_OPENROUTER_MANIM_MODEL = "qwen/qwen3-coder"
DEFAULT_OPENROUTER_EMBED_MODEL = "openai/text-embedding-3-small"
DEFAULT_OPENROUTER_SECRET_NAME = "mathsai/openrouter-api-key"
DEFAULT_OPENROUTER_SSM_PARAM = "/mathsai/openrouter_api_key"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Process-level caches (prevent repeated secret lookups and runaway API calls)
_CACHED_OPENROUTER_KEY: str | None = None
_CIRCUIT_TRIPPED_REASON: str | None = None


class LLMCallBlockedError(RuntimeError):
    """Raised when the circuit breaker stops further LLM calls to prevent retries/cost."""


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str  # "openrouter" | "bedrock"
    model: str


def reset_circuit_breaker() -> None:
    """Clears circuit breaker state (intended for unit tests)."""
    global _CIRCUIT_TRIPPED_REASON
    _CIRCUIT_TRIPPED_REASON = None


def _check_circuit() -> None:
    if _CIRCUIT_TRIPPED_REASON:
        raise LLMCallBlockedError(
            f"LLM circuit breaker open (no retries allowed): {_CIRCUIT_TRIPPED_REASON}"
        )


def _trip_circuit(reason: str) -> None:
    global _CIRCUIT_TRIPPED_REASON
    _CIRCUIT_TRIPPED_REASON = reason


def get_openrouter_api_key(region: str | None = None) -> str:
    """Fetches OpenRouter key once from env, AWS Secrets Manager, or SSM (never logs key)."""
    global _CACHED_OPENROUTER_KEY
    if _CACHED_OPENROUTER_KEY:
        return _CACHED_OPENROUTER_KEY

    env_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if env_key:
        _CACHED_OPENROUTER_KEY = env_key
        return env_key

    aws_region = region or os.getenv("AWS_REGION", "ap-south-1")
    if os.getenv("DISABLE_AWS_SECRET_LOOKUP", "false").lower() != "true":
        try:
            import boto3
        except ImportError:
            boto3 = None  # type: ignore[assignment]

        if boto3 is not None:
            # 1. AWS Secrets Manager (user's preferred store)
            secret_name = os.getenv("OPENROUTER_SECRET_NAME", DEFAULT_OPENROUTER_SECRET_NAME)
            try:
                sm = boto3.client("secretsmanager", region_name=aws_region)
                raw = (sm.get_secret_value(SecretId=secret_name).get("SecretString") or "").strip()
                if raw:
                    if raw.startswith("{"):
                        parsed = json.loads(raw)
                        key = str(
                            parsed.get("OPENROUTER_API_KEY")
                            or parsed.get("openrouter_api_key")
                            or parsed.get("api_key")
                            or next(iter(parsed.values()), "")
                        ).strip()
                    else:
                        key = raw
                    if key:
                        _CACHED_OPENROUTER_KEY = key
                        return key
            except Exception:
                pass

            # 2. AWS SSM Parameter Store (free fallback)
            ssm_param = os.getenv("OPENROUTER_SSM_PARAM", DEFAULT_OPENROUTER_SSM_PARAM)
            try:
                ssm = boto3.client("ssm", region_name=aws_region)
                val = (ssm.get_parameter(Name=ssm_param, WithDecryption=True).get("Parameter", {}).get("Value") or "").strip()
                if val:
                    _CACHED_OPENROUTER_KEY = val
                    return val
            except Exception:
                pass

    reason = f"OpenRouter API key not found in env, Secrets Manager ({DEFAULT_OPENROUTER_SECRET_NAME}), or SSM ({DEFAULT_OPENROUTER_SSM_PARAM})"
    _trip_circuit(reason)
    raise LLMCallBlockedError(reason)


def _call_openrouter_http(
    prompt: str,
    system_prompt: str,
    model_id: str,
    api_key: str,
    json_mode: bool = True,
    timeout_sec: float = 45.0,
) -> str:
    import httpx

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://13-233-22-175.sslip.io",
        "X-Title": "MathsAI Content Factory",
    }
    body: dict = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 2048,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    # Strictly 1 single HTTP request — NO automatic retries!
    resp = httpx.post(
        f"{OPENROUTER_BASE_URL}/chat/completions",
        headers=headers,
        json=body,
        timeout=timeout_sec,
    )
    if resp.status_code >= 400:
        err_msg = f"OpenRouter HTTP {resp.status_code}: {resp.text[:250]}"
        if resp.status_code in (401, 402, 403, 404, 429):
            _trip_circuit(err_msg)
        raise RuntimeError(err_msg)

    data = resp.json()
    return str(data["choices"][0]["message"]["content"]).strip()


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
        config=Config(read_timeout=int(timeout_sec), connect_timeout=10, retries={"max_attempts": 1}),
    )
    resp = client.converse(
        modelId=model_id,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"temperature": 0.2, "maxTokens": 2048},
    )
    blocks = resp["output"]["message"]["content"]
    return "".join(b.get("text", "") for b in blocks if isinstance(b, dict)).strip()


def generate_text(
    prompt: str,
    system_prompt: str,
    model_id: str | None = None,
    for_code: bool = False,
    json_mode: bool = True,
    openrouter_caller: Callable[..., str] | None = None,
    bedrock_caller: Callable[..., str] | None = None,
    openrouter_api_key: str | None = None,
) -> LLMResponse:
    """
    Single-attempt LLM call (NO multiple retries).
    Dispatches to OpenRouter when LLM_PROVIDER=openrouter, or AWS Bedrock when LLM_PROVIDER=bedrock.
    """
    _check_circuit()
    provider = os.getenv("LLM_PROVIDER", "openrouter").lower()

    if provider == "openrouter":
        default_model = DEFAULT_OPENROUTER_MANIM_MODEL if for_code else DEFAULT_OPENROUTER_MODEL
        env_key = "OPENROUTER_MANIM_MODEL" if for_code else "OPENROUTER_MODEL"
        resolved_model = model_id or os.getenv(env_key, default_model)
        key = openrouter_api_key if openrouter_api_key is not None else get_openrouter_api_key()
        if not key:
            _trip_circuit("Empty OpenRouter API key")
            raise LLMCallBlockedError("Empty OpenRouter API key")
        caller = openrouter_caller or _call_openrouter_http
        text = caller(
            prompt=prompt,
            system_prompt=system_prompt,
            model_id=resolved_model,
            api_key=key,
            json_mode=json_mode,
        )
        return LLMResponse(text=text, provider="openrouter", model=resolved_model)

    if provider == "bedrock":
        default_model = DEFAULT_BEDROCK_MANIM_MODEL if for_code else DEFAULT_BEDROCK_MODEL
        env_key = "BEDROCK_MANIM_MODEL_ID" if for_code else "BEDROCK_MODEL_ID"
        resolved_model = model_id or os.getenv(env_key, default_model)
        region = os.getenv("BEDROCK_REGION", os.getenv("AWS_REGION", "ap-south-1"))
        caller = bedrock_caller or _call_bedrock_converse
        text = caller(
            prompt=prompt,
            system_prompt=system_prompt,
            model_id=resolved_model,
            region=region,
        )
        return LLMResponse(text=text, provider="bedrock", model=resolved_model)

    raise ValueError(f"Unsupported LLM_PROVIDER='{provider}'. Use 'openrouter', 'bedrock', or 'mock'.")


def generate_with_bedrock(
    prompt: str,
    system_prompt: str,
    model_id: str | None = None,
    bedrock_caller: Callable[..., str] | None = None,
) -> LLMResponse:
    """Backward-compatible helper for Bedrock callers (single attempt, max_attempts=1)."""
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

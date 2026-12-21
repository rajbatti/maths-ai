"""
LLM Router: Gemini (Primary) -> AWS Bedrock (Automatic Fallback on Rate Limit / Errors).

Secret resolution order for GEMINI_API_KEY (never hardcoded, never logged):
  1. Environment variable: GEMINI_API_KEY
  2. AWS SSM Parameter Store (FREE standard tier): /mathsai/gemini_api_key (override via GEMINI_SSM_PARAM)
  3. AWS Secrets Manager ($0.40/mo/secret): mathsai/gemini-api-key (override via GEMINI_SECRET_NAME)

When Gemini returns HTTP 429 (quota/rate limit), 5xx, timeout, or the key is unavailable,
calls automatically fall back to Amazon Bedrock Converse API using the EC2/Fargate IAM role.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Callable

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-helium"
DEFAULT_BEDROCK_MODEL = "amazon.nova-lite-v1:0"
DEFAULT_SSM_PARAM = "/mathsai/gemini_api_key"
DEFAULT_SECRET_NAME = "mathsai/gemini-api-key"

RETRYABLE_FALLBACK_STATUSES = {408, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str  # "gemini" | "bedrock"
    model: str
    fallback_reason: str | None = None


def _get_gemini_api_key(region: str) -> str | None:
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key

    # Only probe AWS stores when enabled (keeps offline unit tests instant)
    if os.getenv("DISABLE_AWS_SECRET_LOOKUP", "false").lower() == "true":
        return None

    try:
        import boto3
    except ImportError:
        return None

    # 1. Try AWS SSM Parameter Store (free standard tier)
    ssm_param = os.getenv("GEMINI_SSM_PARAM", DEFAULT_SSM_PARAM)
    try:
        ssm = boto3.client("ssm", region_name=region)
        resp = ssm.get_parameter(Name=ssm_param, WithDecryption=True)
        val = (resp.get("Parameter", {}).get("Value") or "").strip()
        if val:
            return val
    except Exception:
        pass

    # 2. Try AWS Secrets Manager (optional)
    secret_name = os.getenv("GEMINI_SECRET_NAME", DEFAULT_SECRET_NAME)
    try:
        sm = boto3.client("secretsmanager", region_name=region)
        resp = sm.get_secret_value(SecretId=secret_name)
        raw = (resp.get("SecretString") or "").strip()
        if not raw:
            return None
        if raw.startswith("{"):
            parsed = json.loads(raw)
            val = str(parsed.get("GEMINI_API_KEY") or parsed.get("api_key") or "").strip()
            return val or None
        return raw
    except Exception:
        return None


def _call_gemini_http(
    prompt: str,
    system_prompt: str,
    api_key: str,
    model: str,
    json_mode: bool = True,
    timeout_sec: float = 30.0,
) -> str:
    import httpx

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    gen_config: dict[str, Any] = {"temperature": 0.2}
    if json_mode:
        gen_config["responseMimeType"] = "application/json"

    body: dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_config,
    }
    resp = httpx.post(
        url,
        params={"key": api_key},
        json=body,
        timeout=timeout_sec,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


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


def _is_limit_or_transient_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    if any(tok in msg for tok in ("429", "quota", "rate limit", "resource_exhausted", "503", "502", "504", "500", "timeout")):
        return True
    try:
        import httpx

        if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
            return True
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in RETRYABLE_FALLBACK_STATUSES:
            return True
    except ImportError:
        pass
    return False


def generate_with_fallback(
    prompt: str,
    system_prompt: str,
    json_mode: bool = True,
    gemini_caller: Callable[..., str] | None = None,
    bedrock_caller: Callable[..., str] | None = None,
    gemini_api_key: str | None = None,
) -> LLMResponse:
    """
    Calls Gemini (default: gemini-helium) first, and automatically falls back to
    AWS Bedrock (default: amazon.nova-lite-v1:0) if Gemini hits a rate/quota limit,
    transient error, or no Gemini API key is available.
    """
    gemini_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    bedrock_model = os.getenv("BEDROCK_MODEL_ID", DEFAULT_BEDROCK_MODEL)
    bedrock_region = os.getenv("BEDROCK_REGION", os.getenv("AWS_REGION", "ap-south-1"))
    aws_region = os.getenv("AWS_REGION", "ap-south-1")

    key = gemini_api_key if gemini_api_key is not None else _get_gemini_api_key(aws_region)
    run_gemini = gemini_caller or _call_gemini_http
    run_bedrock = bedrock_caller or _call_bedrock_converse

    fallback_reason: str | None = None
    if key:
        try:
            text = run_gemini(
                prompt=prompt,
                system_prompt=system_prompt,
                api_key=key,
                model=gemini_model,
                json_mode=json_mode,
            )
            return LLMResponse(text=text, provider="gemini", model=gemini_model)
        except Exception as exc:
            if not _is_limit_or_transient_error(exc):
                logger.warning("Gemini non-retryable error (%s); falling back to Bedrock.", exc)
            fallback_reason = str(exc)[:240]
            logger.warning("Gemini failed (%s) -> falling back to AWS Bedrock (%s).", fallback_reason, bedrock_model)
    else:
        fallback_reason = "GEMINI_API_KEY not found in env, SSM, or Secrets Manager"
        logger.info("%s -> routing directly to AWS Bedrock (%s).", fallback_reason, bedrock_model)

    text = run_bedrock(
        prompt=prompt,
        system_prompt=system_prompt,
        model_id=bedrock_model,
        region=bedrock_region,
    )
    return LLMResponse(
        text=text,
        provider="bedrock",
        model=bedrock_model,
        fallback_reason=fallback_reason,
    )

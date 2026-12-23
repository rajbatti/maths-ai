"""
Google Sign-In verification + lightweight HMAC-SHA256 session JWT for System 2.
Zero heavy cryptography dependencies (pure Python stdlib + httpx).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from typing import Any

import httpx

TOKEN_TTL_SEC = 60 * 60 * 24 * 30  # 30 days


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    pad = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + pad)


def _jwt_secret() -> bytes:
    return os.getenv("JWT_SECRET", "mathsai-dev-jwt-secret-change-in-prod").encode("utf-8")


def create_session_jwt(user_id: str, email: str, name: str) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": user_id,
                "email": email,
                "name": name,
                "iat": int(time.time()),
                "exp": int(time.time()) + TOKEN_TTL_SEC,
            },
            separators=(",", ":"),
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def verify_session_jwt(token: str) -> dict[str, Any] | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = _b64url_encode(hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest())
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def verify_google_token(id_token: str | None = None, access_token: str | None = None) -> dict[str, str]:
    """
    Verifies a Google ID token (preferred) or access token directly against Google APIs.
    Checks `aud` against GOOGLE_CLIENT_IDS (comma-separated) when configured.
    """
    allowed_auds = {a.strip() for a in os.getenv("GOOGLE_CLIENT_IDS", "").split(",") if a.strip()}

    if id_token:
        resp = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": id_token},
            timeout=10.0,
        )
        if resp.status_code != 200:
            raise ValueError("Invalid Google ID token")
        info = resp.json()
        if allowed_auds and info.get("aud") not in allowed_auds:
            raise ValueError("Google token audience mismatch")
        if str(info.get("email_verified", "true")).lower() not in ("true", "1"):
            raise ValueError("Google email not verified")
        sub = str(info.get("sub") or "")
        if not sub:
            raise ValueError("Missing Google subject claim")
        return {
            "google_sub": sub,
            "email": str(info.get("email") or ""),
            "name": str(info.get("name") or info.get("email") or "MathsAI Student"),
            "avatar_url": str(info.get("picture") or ""),
        }

    if access_token:
        resp = httpx.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10.0,
        )
        if resp.status_code != 200:
            raise ValueError("Invalid Google access token")
        info = resp.json()
        sub = str(info.get("sub") or "")
        if not sub:
            raise ValueError("Missing Google subject claim")
        return {
            "google_sub": sub,
            "email": str(info.get("email") or ""),
            "name": str(info.get("name") or info.get("email") or "MathsAI Student"),
            "avatar_url": str(info.get("picture") or ""),
        }

    raise ValueError("Either id_token or access_token is required")


def deterministic_user_uuid(google_sub: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"mathsai:google:{google_sub}"))

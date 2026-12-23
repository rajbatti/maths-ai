from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from app.auth import create_session_jwt, deterministic_user_uuid, verify_google_token, verify_session_jwt
from app.database import store

router = APIRouter(prefix="/v1/auth", tags=["auth"])


class GoogleLoginRequest(BaseModel):
    id_token: str | None = None
    access_token: str | None = None


class AuthUserResponse(BaseModel):
    user_id: str
    email: str
    name: str
    avatar_url: str
    token: str


def _upsert_user_in_postgres(user_id: str, profile: dict[str, str]) -> None:
    pg_url = getattr(store, "_pg_conn_url", None)
    if not pg_url:
        return
    import psycopg

    with psycopg.connect(pg_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id       UUID PRIMARY KEY,
                    google_sub    TEXT UNIQUE,
                    email         TEXT UNIQUE NOT NULL,
                    name          TEXT NOT NULL,
                    avatar_url    TEXT,
                    created_at    TIMESTAMP NOT NULL DEFAULT NOW(),
                    last_login_at TIMESTAMP NOT NULL DEFAULT NOW()
                );
                """
            )
            cur.execute(
                """
                INSERT INTO users (user_id, google_sub, email, name, avatar_url, last_login_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (google_sub) DO UPDATE SET
                    email = EXCLUDED.email,
                    name = EXCLUDED.name,
                    avatar_url = EXCLUDED.avatar_url,
                    last_login_at = EXCLUDED.last_login_at
                """,
                (
                    user_id,
                    profile["google_sub"],
                    profile["email"],
                    profile["name"],
                    profile["avatar_url"],
                    datetime.now(timezone.utc),
                ),
            )
        conn.commit()


@router.post("/google", response_model=AuthUserResponse)
def google_sign_in(req: GoogleLoginRequest) -> AuthUserResponse:
    try:
        profile = verify_google_token(id_token=req.id_token, access_token=req.access_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    user_id = deterministic_user_uuid(profile["google_sub"])
    _upsert_user_in_postgres(user_id, profile)
    jwt_token = create_session_jwt(user_id=user_id, email=profile["email"], name=profile["name"])

    return AuthUserResponse(
        user_id=user_id,
        email=profile["email"],
        name=profile["name"],
        avatar_url=profile["avatar_url"],
        token=jwt_token,
    )


@router.get("/me")
def get_me(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    claims = verify_session_jwt(token)
    if not claims:
        raise HTTPException(status_code=401, detail="Invalid or expired session token")
    return {
        "user_id": claims["sub"],
        "email": claims.get("email", ""),
        "name": claims.get("name", ""),
    }

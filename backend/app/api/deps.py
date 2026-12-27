"""FastAPI authentication dependencies and lightweight rate limiter."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

import jwt
from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.errors import AppError, AuthError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User


def resolve_user_from_token(db: Session, token: str | None) -> User:
    """Validate JWT bearer token and return the isolated User ORM record.

    Shared by FastAPI REST endpoints AND the FastMCP server.
    """
    if not token:
        raise AuthError("Missing bearer token. Provide 'Authorization: Bearer <token>'.")
    raw = token.strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    if not raw:
        raise AuthError("Empty bearer token.")
    try:
        payload = decode_access_token(raw)
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Token has expired.", code="TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Invalid authentication token.", code="INVALID_TOKEN") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise AuthError("Token missing subject claim.", code="INVALID_TOKEN")

    user = db.get(User, str(user_id))
    if not user:
        raise AuthError("Authenticated user no longer exists.", code="USER_NOT_FOUND")
    from app.core.config import settings
    if user.email.lower() == "aarav@twiggygenie.ai" and not settings.demo_user_enabled:
        raise AuthError("Demo account access is disabled in production.", code="DEMO_LOGIN_DISABLED")
    return user


def get_current_user(
    authorization: str | None = Header(default=None),
    token: str | None = None,
    db: Session = Depends(get_db),
) -> User:
    """Extract bearer token from Authorization header (or ?token= for SSE EventSource)."""
    bearer = authorization or (f"Bearer {token}" if token else None)
    return resolve_user_from_token(db, bearer)


class SlidingWindowRateLimiter:
    """Lightweight in-memory per-IP rate limiter (zero external Redis requirement)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise AppError(
                    "RATE_LIMITED",
                    "Too many requests. Please slow down and try again shortly.",
                    status_code=429,
                )
            q.append(now)


rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"

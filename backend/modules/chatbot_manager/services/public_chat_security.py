"""
Phase 1 security primitives for the public chatbot endpoint:
  1. Domain allowlist (Origin / Referer validation)
  2. Sliding-window rate limiting per-IP and per-bot

Single-process in-memory store. Acceptable for Phase 1 (single-pod) — graduate
to Redis when we go multi-pod.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, Request, status

logger = logging.getLogger(__name__)

# Always-allowed dev origins
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}

# In-memory sliding window store
_lock = threading.Lock()
_buckets: Dict[str, Deque[float]] = {}
_WINDOW_SECONDS = 60


# ────────────────────────────────────────────────────────────────────────────
# Domain allowlist
# ────────────────────────────────────────────────────────────────────────────

def _extract_host(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        parsed = urlparse(value if "://" in value else f"http://{value}")
        return (parsed.hostname or "").lower() or None
    except Exception:
        return None


def _domain_matches(host: str, pattern: str) -> bool:
    """Match host against an allow-list pattern.

    - exact match: `example.com` matches `example.com`
    - wildcard subdomain: `*.example.com` matches `app.example.com`,
      `a.b.example.com`, but not `example.com` itself.
    """
    host = (host or "").lower().strip()
    pattern = (pattern or "").lower().strip()
    if not host or not pattern:
        return False
    if pattern == host:
        return True
    if pattern.startswith("*."):
        suffix = pattern[1:]  # ".example.com"
        return host.endswith(suffix) and host != suffix.lstrip(".")
    return False


def assert_origin_allowed(request: Request, allowed_domains: List[str]) -> None:
    """Raise 403 if the Origin/Referer is not on the allowlist.

    - Empty allowlist == allow any origin (Phase 1 default).
    - localhost / 127.0.0.1 always allowed for dev.
    - If neither Origin nor Referer is present (server-to-server, curl)
      the request is allowed (allowlist is meant for browsers/widgets).
    """
    if not allowed_domains:
        return

    origin_host = _extract_host(request.headers.get("origin"))
    referer_host = _extract_host(request.headers.get("referer"))
    candidate = origin_host or referer_host
    if not candidate:
        return  # non-browser caller — let rate-limiter still gate them

    if candidate in _LOCAL_HOSTS:
        return

    for pattern in allowed_domains:
        if _domain_matches(candidate, pattern):
            return

    logger.info(
        "[public_chat] domain blocked candidate=%s allowed=%s",
        candidate, allowed_domains,
    )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Origin '{candidate}' is not allowed to embed this chatbot.",
    )


# ────────────────────────────────────────────────────────────────────────────
# Rate limiting (sliding window, in-memory)
# ────────────────────────────────────────────────────────────────────────────

def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


def _check_bucket(key: str, limit: int) -> None:
    """Raise 429 if `key` has exceeded `limit` requests within the window."""
    now = time.time()
    cutoff = now - _WINDOW_SECONDS
    with _lock:
        bucket = _buckets.setdefault(key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(bucket[0] + _WINDOW_SECONDS - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Try again in {retry_after}s.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)


def enforce_rate_limit(
    request: Request,
    *,
    bot_id: str,
    per_ip_limit: int,
    per_bot_limit: int,
) -> None:
    """Apply per-IP and per-bot sliding window rate limits."""
    ip = _client_ip(request)
    if per_ip_limit and per_ip_limit > 0:
        _check_bucket(f"ip:{bot_id}:{ip}", per_ip_limit)
    if per_bot_limit and per_bot_limit > 0:
        _check_bucket(f"bot:{bot_id}", per_bot_limit)

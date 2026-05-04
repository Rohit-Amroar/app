"""
Phase 1 security primitives for the public chatbot endpoint:
  1. Domain allowlist (Origin / Referer validation, no-bypass when configured)
  2. Sliding-window rate limiting per-IP and per-bot (Mongo-backed, multi-pod safe)

Mongo collection `chatbot_rate_buckets` is used as a distributed sliding-window
store. A 120s TTL index removes old entries automatically.
"""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, Request, status

logger = logging.getLogger(__name__)

# Always-allowed dev origins
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}

_WINDOW_SECONDS = 60
_TTL_SECONDS = 120  # 2× window to give Mongo TTL room to clean up
_INDEX_INITIALIZED = False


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

    - exact match (case-insensitive): `example.com` matches `example.com`
    - wildcard subdomain: `*.example.com` matches `app.example.com`,
      `a.b.example.com`, but NOT `example.com` itself, NOT `badexample.com`,
      NOT `example.com.attacker.com`. The leading dot in the suffix is the
      boundary guard — verified in unit tests.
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
    - When allowlist IS configured:
        * localhost / 127.0.0.1 always allowed for dev.
        * Origin or Referer MUST be present (no silent bypass for missing
          headers — closes the curl-without-headers escape hatch).
        * Hostname must match at least one allowlist pattern.
    """
    if not allowed_domains:
        return

    origin_host = _extract_host(request.headers.get("origin"))
    referer_host = _extract_host(request.headers.get("referer"))
    candidate = origin_host or referer_host

    if not candidate:
        # Allowlist is configured → caller MUST identify origin.
        # This blocks curl/server-to-server calls that try to bypass the gate.
        logger.info(
            "[public_chat] origin missing while allowlist configured allowed=%s",
            allowed_domains,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin or Referer header required for this chatbot.",
        )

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
# Rate limiting (Mongo-backed sliding window — multi-pod safe)
# ────────────────────────────────────────────────────────────────────────────

def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


async def _ensure_indexes(db) -> None:
    """Create the TTL index on `chatbot_rate_buckets.created_at` once per process."""
    global _INDEX_INITIALIZED
    if _INDEX_INITIALIZED:
        return
    try:
        await db.chatbot_rate_buckets.create_index(
            "created_at", expireAfterSeconds=_TTL_SECONDS,
            name="rate_bucket_ttl",
        )
        await db.chatbot_rate_buckets.create_index(
            [("key", 1), ("created_at", 1)],
            name="rate_bucket_key_ts",
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("[chatbot_rate_buckets] index init failed: %s", e)
    _INDEX_INITIALIZED = True


async def _check_bucket(db, key: str, limit: int) -> None:
    """Mongo-backed sliding window: count requests in last 60s, then insert."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=_WINDOW_SECONDS)
    count = await db.chatbot_rate_buckets.count_documents({
        "key": key,
        "created_at": {"$gte": cutoff},
    })
    if count >= limit:
        # Find the oldest in-window record to compute Retry-After
        oldest = await db.chatbot_rate_buckets.find_one(
            {"key": key, "created_at": {"$gte": cutoff}},
            sort=[("created_at", 1)],
            projection={"_id": 0, "created_at": 1},
        )
        retry_after = _WINDOW_SECONDS
        if oldest and oldest.get("created_at"):
            oldest_dt = oldest["created_at"]
            # Mongo strips tzinfo on read — re-attach as UTC for safe subtraction
            if oldest_dt.tzinfo is None:
                oldest_dt = oldest_dt.replace(tzinfo=timezone.utc)
            elapsed = (now - oldest_dt).total_seconds()
            retry_after = max(1, int(_WINDOW_SECONDS - elapsed))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )
    await db.chatbot_rate_buckets.insert_one({
        "id": str(uuid.uuid4()),
        "key": key,
        "created_at": now,
    })


async def enforce_rate_limit(
    db,
    request: Request,
    *,
    bot_id: str,
    per_ip_limit: int,
    per_bot_limit: int,
) -> None:
    """Apply per-IP and per-bot sliding window rate limits (multi-pod safe)."""
    await _ensure_indexes(db)
    ip = _client_ip(request)
    if per_ip_limit and per_ip_limit > 0:
        await _check_bucket(db, f"ip:{bot_id}:{ip}", per_ip_limit)
    if per_bot_limit and per_bot_limit > 0:
        await _check_bucket(db, f"bot:{bot_id}", per_bot_limit)


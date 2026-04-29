"""
Quota Enforcement Dependency (Round 2 / Batch C — Apr 30 2026)
==============================================================

`enforce_quota(key, increment=1)` is a FastAPI dependency that:

    1. Reads the current usage for `key` for the caller's tenant.
    2. If `current_usage + increment > limit` → 429 with X-Quota-* headers.
    3. Otherwise increments the counter and returns the post-state dict
       (downstream handlers receive this as a function arg if they accept
       the dependency).

Feature flag: `PLATFORM_QUOTA_ENFORCEMENT_ENABLED` (default false). When
disabled, the dependency still records usage but never returns 429 — useful
for pilot/observation mode.

Super-admin bypass: `current_user.is_super_admin == True` short-circuits
without recording or rejecting.
"""
from __future__ import annotations

import logging
import os
from typing import Callable, Awaitable, Dict, Any

from fastapi import Depends, HTTPException

from shared.auth import get_current_user
from shared.models import User
from modules.platform.services.quota_service import (
    get_quota,
    increment_usage,
)

logger = logging.getLogger(__name__)


def _enforcement_enabled() -> bool:
    return (
        os.environ.get("PLATFORM_QUOTA_ENFORCEMENT_ENABLED", "false").lower()
        == "true"
    )


def enforce_quota(
    key: str, *, increment: int = 1
) -> Callable[..., Awaitable[Dict[str, Any]]]:
    """Build a FastAPI dependency that enforces (and records) one quota."""

    async def _checker(
        current_user: User = Depends(get_current_user),
    ) -> Dict[str, Any]:
        tenant_id = getattr(current_user, "tenant_id", None)
        if not tenant_id:
            raise HTTPException(status_code=401, detail="Invalid authentication")

        if getattr(current_user, "is_super_admin", False):
            # Super admins are never quota-blocked; we still log usage so
            # admins see real-world numbers.
            await increment_usage(
                tenant_id=tenant_id, key=key, delta=increment
            )
            return await get_quota(tenant_id, key)

        # Pre-flight peek (don't increment yet).
        pre = await get_quota(tenant_id, key)
        limit = pre.get("limit")
        usage = int(pre.get("current_usage") or 0)
        if (
            limit is not None
            and pre.get("status") != "unknown"
            and usage + increment > int(limit)
            and _enforcement_enabled()
        ):
            logger.warning(
                "[quota] DENY tenant=%s key=%s usage=%d delta=%d limit=%s",
                tenant_id, key, usage, increment, limit,
            )
            raise HTTPException(
                status_code=429,
                detail=f"Quota exceeded: {key}",
                headers={
                    "X-Quota-Key": key,
                    "X-Quota-Limit": str(limit),
                    "X-Quota-Usage": str(usage),
                    "X-Quota-Period": str(pre.get("period") or "total"),
                },
            )

        allowed, state = await increment_usage(
            tenant_id=tenant_id, key=key, delta=increment
        )
        if not allowed and _enforcement_enabled():
            logger.warning(
                "[quota] DENY-postcheck tenant=%s key=%s state=%s",
                tenant_id, key, state,
            )
            raise HTTPException(
                status_code=429,
                detail=f"Quota exceeded: {key}",
                headers={
                    "X-Quota-Key": key,
                    "X-Quota-Limit": str(state.get("limit") or ""),
                    "X-Quota-Usage": str(state.get("current_usage") or ""),
                    "X-Quota-Period": str(state.get("period") or "total"),
                },
            )
        return state

    _checker.__name__ = f"enforce_quota_{key.replace('.', '_')}"
    return _checker


__all__ = ["enforce_quota"]

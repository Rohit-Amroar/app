"""
Quota Service (Round 2 / Batch C — Apr 30 2026)
================================================

Per-tenant usage counters with period-aware rollover.

Storage: `tenant_quotas` collection. Unique on (tenant_id, key).

Schema:
    {
        id, tenant_id, key,
        limit:          int   — overrides catalog default; None ⇒ use catalog.
        period:         str   — copied from catalog at row create.
        current_usage:  int
        window_start:   datetime  — start of the active period.
        updated_at, created_at
    }

The service is intentionally decoupled from the enforcement decorator so it
can be called directly by code paths that want to record usage *after*
mutation (e.g. a scheduled job back-counting historical sends).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Optional, Tuple

from config.database import db

logger = logging.getLogger(__name__)


def _period_window_start(period: str, now: Optional[datetime] = None) -> datetime:
    """Return the canonical start-of-window datetime for a period."""
    now = now or datetime.now(timezone.utc)
    if period == "daily":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "monthly":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    # total → fixed epoch (never rolls over)
    return datetime(2000, 1, 1, tzinfo=timezone.utc)


async def _ensure_indexes() -> None:
    coll = db.tenant_quotas
    await coll.create_index([("tenant_id", 1), ("key", 1)], unique=True)
    await coll.create_index([("tenant_id", 1)])


async def _get_catalog_entry(key: str) -> Optional[Dict[str, Any]]:
    return await db.quota_catalog.find_one(
        {"key": key, "is_active": True}, {"_id": 0}
    )


async def get_quota(tenant_id: str, key: str) -> Dict[str, Any]:
    """
    Return the live state for one quota:
        {
            key, limit, current_usage, period, window_start,
            remaining, percent, status   ← computed
        }

    If no tenant override exists, returns a synthetic doc using the catalog
    default (current_usage=0). NEVER raises — unknown keys return a stub
    with `status=unknown` so the caller can fail-open or log.
    """
    catalog = await _get_catalog_entry(key)
    if catalog is None:
        return {
            "key": key, "limit": None, "current_usage": 0,
            "period": "total", "remaining": None,
            "percent": 0.0, "status": "unknown",
        }

    row = await db.tenant_quotas.find_one(
        {"tenant_id": tenant_id, "key": key}, {"_id": 0}
    )

    period = catalog["period"]
    window_start = _period_window_start(period)

    # Rollover: if the stored window_start is older than the current window
    # for monthly/daily quotas, reset the counter virtually.
    usage = 0
    if row is not None:
        stored_ws = row.get("window_start")
        if isinstance(stored_ws, datetime) and stored_ws.tzinfo is None:
            stored_ws = stored_ws.replace(tzinfo=timezone.utc)
        if period in {"daily", "monthly"} and stored_ws and stored_ws < window_start:
            usage = 0
        else:
            usage = int(row.get("current_usage") or 0)

    limit = (
        row.get("limit")
        if row is not None and row.get("limit") is not None
        else catalog["default_limit"]
    )
    limit = int(limit)

    remaining = max(0, limit - usage)
    percent = (usage / limit * 100.0) if limit > 0 else 0.0
    if usage >= limit:
        status = "exceeded"
    elif percent >= 80.0:
        status = "warning"
    else:
        status = "ok"

    return {
        "key": key,
        "label": catalog.get("label"),
        "category": catalog.get("category"),
        "unit": catalog.get("unit"),
        "limit": limit,
        "current_usage": usage,
        "period": period,
        "window_start": window_start.isoformat(),
        "remaining": remaining,
        "percent": round(percent, 2),
        "status": status,
    }


async def list_tenant_quotas(tenant_id: str) -> list[Dict[str, Any]]:
    """Return every catalog quota with the tenant's current usage layered."""
    cursor = db.quota_catalog.find(
        {"is_active": True}, {"_id": 0}
    ).sort([("category", 1), ("sort_order", 1)])
    catalog_rows = await cursor.to_list(None)
    out: list[Dict[str, Any]] = []
    for row in catalog_rows:
        live = await get_quota(tenant_id, row["key"])
        out.append({**row, **live})
    return out


async def set_tenant_limit(
    *, tenant_id: str, key: str, limit: Optional[int]
) -> Dict[str, Any]:
    """Override the catalog default for one quota. Pass `limit=None` to clear."""
    catalog = await _get_catalog_entry(key)
    if catalog is None:
        raise ValueError(f"Unknown quota key: {key}")

    await _ensure_indexes()
    now = datetime.now(timezone.utc)
    update: Dict[str, Any] = {
        "$setOnInsert": {
            "id": str(uuid.uuid4()),
            "created_at": now,
            "current_usage": 0,
            "window_start": _period_window_start(catalog["period"]),
        },
        "$set": {
            "period": catalog["period"],
            "updated_at": now,
            "limit": limit,
        },
    }
    await db.tenant_quotas.update_one(
        {"tenant_id": tenant_id, "key": key}, update, upsert=True
    )
    logger.info(
        "[quota] limit set tenant=%s key=%s limit=%s", tenant_id, key, limit
    )
    return await get_quota(tenant_id, key)


async def reset_usage(tenant_id: str, key: str) -> Dict[str, Any]:
    """Force-reset the current usage to zero for an active window (admin op)."""
    catalog = await _get_catalog_entry(key)
    if catalog is None:
        raise ValueError(f"Unknown quota key: {key}")
    now = datetime.now(timezone.utc)
    await db.tenant_quotas.update_one(
        {"tenant_id": tenant_id, "key": key},
        {"$set": {
            "current_usage": 0,
            "window_start": _period_window_start(catalog["period"]),
            "updated_at": now,
        }},
        upsert=True,
    )
    return await get_quota(tenant_id, key)


async def increment_usage(
    *, tenant_id: str, key: str, delta: int = 1
) -> Tuple[bool, Dict[str, Any]]:
    """
    Atomically add `delta` to current_usage for the active window.

    Returns (allowed, state). When the post-increment usage exceeds the
    limit, allowed=False and the increment is reverted (so usage never
    goes above limit on the persisted row by more than `delta`-1 max).

    Concurrency note: we use Mongo's `$inc` for atomicity, then check the
    returned post-image. If denied, we $inc by -delta to revert. This is
    eventually-consistent — bursts may briefly overshoot but converge.
    """
    catalog = await _get_catalog_entry(key)
    if catalog is None:
        # Unknown key → fail-open (don't block traffic on a typo).
        return True, {"key": key, "status": "unknown"}

    await _ensure_indexes()
    now = datetime.now(timezone.utc)
    period = catalog["period"]
    window_start = _period_window_start(period, now)

    # Check rollover and reset if needed (do BEFORE the inc).
    existing = await db.tenant_quotas.find_one(
        {"tenant_id": tenant_id, "key": key}, {"_id": 0}
    )
    if existing is not None and period in {"daily", "monthly"}:
        stored_ws = existing.get("window_start")
        if isinstance(stored_ws, datetime) and stored_ws.tzinfo is None:
            stored_ws = stored_ws.replace(tzinfo=timezone.utc)
        if stored_ws is None or stored_ws < window_start:
            await db.tenant_quotas.update_one(
                {"tenant_id": tenant_id, "key": key},
                {"$set": {
                    "current_usage": 0,
                    "window_start": window_start,
                    "updated_at": now,
                }},
            )

    # Atomic increment; upserts the row if missing.
    res = await db.tenant_quotas.find_one_and_update(
        {"tenant_id": tenant_id, "key": key},
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "created_at": now,
                "limit": None,
                "period": period,
                "window_start": window_start,
            },
            "$inc": {"current_usage": delta},
            "$set": {"updated_at": now},
        },
        upsert=True,
        return_document=True,  # post-update image
        projection={"_id": 0},
    )

    limit = (
        (res.get("limit") if res and res.get("limit") is not None else None)
        or catalog["default_limit"]
    )
    usage = int(res.get("current_usage") or 0) if res else delta

    if usage > int(limit):
        # Revert overshoot to keep the persisted counter capped at limit
        # (within race tolerance).
        await db.tenant_quotas.update_one(
            {"tenant_id": tenant_id, "key": key},
            {"$inc": {"current_usage": -delta}},
        )
        state = await get_quota(tenant_id, key)
        return False, state

    state = await get_quota(tenant_id, key)
    return True, state


__all__ = [
    "get_quota",
    "list_tenant_quotas",
    "set_tenant_limit",
    "reset_usage",
    "increment_usage",
]

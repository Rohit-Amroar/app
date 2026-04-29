"""
Tenant Password Policy Service (Round 2 / Batch C — Apr 30 2026)
================================================================

Single-document-per-tenant policy controlling the password rules new users
must meet.

Storage: `tenant_password_policies` — one row per tenant.
Schema:
    {
        id, tenant_id,
        min_length:        int   (default 8, min 6, max 128)
        require_uppercase: bool  (default True)
        require_lowercase: bool  (default True)
        require_digit:     bool  (default True)
        require_special:   bool  (default False)
        max_age_days:      int|None (None ⇒ never expires; default None)
        history_count:     int   (passwords remembered; default 0)
        updated_at, created_at
    }

The validator is pure-python and exposed via `validate_password()` so any
auth/registration endpoint can call it without tenant-scope concerns.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from config.database import db

logger = logging.getLogger(__name__)


DEFAULT_POLICY: Dict[str, Any] = {
    "min_length": 8,
    "require_uppercase": True,
    "require_lowercase": True,
    "require_digit": True,
    "require_special": False,
    "max_age_days": None,
    "history_count": 0,
}

_SPECIAL_CHARS = re.compile(r"[!@#\$%\^&\*\(\)_\+\-=\[\]\{\};:'\",\.<>/\?\\|`~]")


async def get_policy(tenant_id: str) -> Dict[str, Any]:
    row = await db.tenant_password_policies.find_one(
        {"tenant_id": tenant_id}, {"_id": 0}
    )
    if row is None:
        return {**DEFAULT_POLICY, "tenant_id": tenant_id, "is_default": True}
    out = {**DEFAULT_POLICY, **row, "is_default": False}
    return out


async def upsert_policy(
    *, tenant_id: str, **fields,
) -> Dict[str, Any]:
    allowed = set(DEFAULT_POLICY.keys())
    payload: Dict[str, Any] = {}
    for k, v in fields.items():
        if k not in allowed:
            continue
        if k == "min_length":
            v = max(6, min(128, int(v)))
        elif k in {"require_uppercase", "require_lowercase",
                   "require_digit", "require_special"}:
            v = bool(v)
        elif k == "max_age_days":
            v = None if v in (None, 0) else max(1, int(v))
        elif k == "history_count":
            v = max(0, min(24, int(v)))
        payload[k] = v
    if not payload:
        return await get_policy(tenant_id)
    now = datetime.now(timezone.utc)
    await db.tenant_password_policies.update_one(
        {"tenant_id": tenant_id},
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "created_at": now,
            },
            "$set": {**payload, "tenant_id": tenant_id, "updated_at": now},
        },
        upsert=True,
    )
    logger.info("[password-policy] upsert tenant=%s fields=%s",
                tenant_id, list(payload.keys()))
    return await get_policy(tenant_id)


def validate_password(policy: Dict[str, Any], password: str) -> List[str]:
    """Return a list of human-readable failure reasons; empty = valid."""
    errors: List[str] = []
    if password is None or not isinstance(password, str):
        return ["Password is required."]

    min_length = int(policy.get("min_length") or 8)
    if len(password) < min_length:
        errors.append(f"Must be at least {min_length} characters.")

    if policy.get("require_uppercase") and not re.search(r"[A-Z]", password):
        errors.append("Must contain an uppercase letter.")
    if policy.get("require_lowercase") and not re.search(r"[a-z]", password):
        errors.append("Must contain a lowercase letter.")
    if policy.get("require_digit") and not re.search(r"\d", password):
        errors.append("Must contain a digit.")
    if policy.get("require_special") and not _SPECIAL_CHARS.search(password):
        errors.append("Must contain a special character.")

    return errors


__all__ = [
    "DEFAULT_POLICY",
    "get_policy",
    "upsert_policy",
    "validate_password",
]

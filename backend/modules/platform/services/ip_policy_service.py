"""
Tenant IP Policy Service (Round 2 / Batch C — Apr 30 2026)
==========================================================

Per-tenant allow/deny rules expressed as CIDR blocks.

Storage: `tenant_ip_policies` — one row per rule.
Schema:
    {
        id, tenant_id, mode ("allow"|"deny"),
        cidr,        — IPv4 or IPv6 CIDR (e.g. "10.0.0.0/8" or "2001:db8::/32")
        label,       — human description
        priority,    — int, ASC; lower wins ties
        is_active:   bool,
        created_at, updated_at
    }

Evaluation rules (deterministic):
    1. If a tenant has zero ACTIVE rules → ALLOW (no policy).
    2. If a tenant has any active "allow" rule, the request IP must
       match at least one allow rule. Otherwise DENY (default-deny mode).
    3. Within that, any matching active "deny" rule WINS (deny overrides allow).
    4. If a tenant has only deny rules and the IP doesn't match any →
       ALLOW (default-allow with explicit blacklist).

Feature flag: `PLATFORM_IP_POLICY_ENFORCEMENT_ENABLED` controls whether
DENY decisions actually block requests; otherwise it logs only.
"""
from __future__ import annotations

import ipaddress
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from config.database import db

logger = logging.getLogger(__name__)


VALID_MODES = {"allow", "deny"}


def _enforcement_enabled() -> bool:
    return (
        os.environ.get("PLATFORM_IP_POLICY_ENFORCEMENT_ENABLED", "false").lower()
        == "true"
    )


async def _ensure_indexes() -> None:
    coll = db.tenant_ip_policies
    await coll.create_index([("tenant_id", 1), ("priority", 1)])
    await coll.create_index([("tenant_id", 1), ("is_active", 1)])


def _parse_cidr(cidr: str) -> ipaddress._BaseNetwork:
    return ipaddress.ip_network(cidr.strip(), strict=False)


def _parse_ip(ip: str) -> ipaddress._BaseAddress:
    return ipaddress.ip_address(ip.strip())


async def list_rules(tenant_id: str) -> List[Dict[str, Any]]:
    cursor = db.tenant_ip_policies.find(
        {"tenant_id": tenant_id}, {"_id": 0}
    ).sort([("priority", 1), ("created_at", 1)])
    return await cursor.to_list(None)


async def create_rule(
    *, tenant_id: str, mode: str, cidr: str, label: str = "",
    priority: int = 100, is_active: bool = True,
) -> Dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid mode: {mode}")
    # Validate CIDR (raises ValueError on bad input).
    parsed = _parse_cidr(cidr)
    await _ensure_indexes()
    now = datetime.now(timezone.utc)
    doc = {
        "id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "mode": mode,
        "cidr": str(parsed),
        "label": label[:200],
        "priority": int(priority),
        "is_active": bool(is_active),
        "created_at": now,
        "updated_at": now,
    }
    await db.tenant_ip_policies.insert_one(doc)
    logger.info(
        "[ip-policy] create tenant=%s mode=%s cidr=%s",
        tenant_id, mode, doc["cidr"],
    )
    return {k: v for k, v in doc.items() if k != "_id"}


async def update_rule(
    *, tenant_id: str, rule_id: str, **fields,
) -> Optional[Dict[str, Any]]:
    allowed = {"mode", "cidr", "label", "priority", "is_active"}
    payload = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if "mode" in payload and payload["mode"] not in VALID_MODES:
        raise ValueError(f"Invalid mode: {payload['mode']}")
    if "cidr" in payload:
        payload["cidr"] = str(_parse_cidr(payload["cidr"]))
    if not payload:
        return await db.tenant_ip_policies.find_one(
            {"id": rule_id, "tenant_id": tenant_id}, {"_id": 0}
        )
    payload["updated_at"] = datetime.now(timezone.utc)
    await db.tenant_ip_policies.update_one(
        {"id": rule_id, "tenant_id": tenant_id}, {"$set": payload}
    )
    return await db.tenant_ip_policies.find_one(
        {"id": rule_id, "tenant_id": tenant_id}, {"_id": 0}
    )


async def delete_rule(*, tenant_id: str, rule_id: str) -> bool:
    res = await db.tenant_ip_policies.delete_one(
        {"id": rule_id, "tenant_id": tenant_id}
    )
    return res.deleted_count > 0


async def evaluate(
    *, tenant_id: str, ip: str
) -> Tuple[bool, Dict[str, Any]]:
    """
    Decide whether to allow `ip` for `tenant_id`.

    Returns (allowed, decision_meta). `decision_meta` contains {reason,
    matched_rule_id?, mode?} and is suitable for audit logging.
    """
    try:
        parsed_ip = _parse_ip(ip)
    except ValueError:
        return True, {"reason": "invalid_ip_skip"}

    rules = await list_rules(tenant_id)
    active = [r for r in rules if r.get("is_active")]
    if not active:
        return True, {"reason": "no_policy"}

    has_allow = any(r["mode"] == "allow" for r in active)

    matched_allow: Optional[Dict[str, Any]] = None
    matched_deny: Optional[Dict[str, Any]] = None
    for r in active:
        try:
            net = _parse_cidr(r["cidr"])
        except ValueError:
            continue
        if parsed_ip.version != net.version:
            continue
        if parsed_ip in net:
            if r["mode"] == "deny" and matched_deny is None:
                matched_deny = r
            elif r["mode"] == "allow" and matched_allow is None:
                matched_allow = r

    # Deny overrides everything.
    if matched_deny is not None:
        return (
            not _enforcement_enabled(),  # logged-only when disabled
            {
                "reason": "deny_match",
                "rule_id": matched_deny["id"],
                "cidr": matched_deny["cidr"],
            },
        )

    if has_allow and matched_allow is None:
        # Default-deny when allow rules exist but none match.
        return (
            not _enforcement_enabled(),
            {"reason": "no_allow_match"},
        )

    if matched_allow is not None:
        return True, {"reason": "allow_match", "rule_id": matched_allow["id"]}

    return True, {"reason": "no_match_default_allow"}


__all__ = [
    "list_rules", "create_rule", "update_rule", "delete_rule", "evaluate",
]

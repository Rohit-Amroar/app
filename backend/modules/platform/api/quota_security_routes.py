"""
Quota & Security Center API (Round 2 / Batch C — Apr 30 2026)
==============================================================

Routes mounted under `/api/platform`:

    Quotas (admin / tenant_admin only):
        GET    /quotas
        GET    /quotas/{key}
        PUT    /quotas/{key}              {limit?: int|null}
        POST   /quotas/{key}/reset

    IP Policies:
        GET    /security/ip-policies
        POST   /security/ip-policies
        PATCH  /security/ip-policies/{id}
        DELETE /security/ip-policies/{id}

    Password Policy:
        GET    /security/password-policy
        PUT    /security/password-policy
        POST   /security/password-policy/validate    {password}

All mutation endpoints require `system.assign_permissions` (sentinel for
tenant admins) — additive, does not affect any existing route.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from shared.auth import get_current_user
from shared.models import User
from shared.services.permission_enforcement import require_permission

from modules.platform.services import quota_service, ip_policy_service, password_policy_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/platform", tags=["Platform Quotas & Security"])


# ---------------------------------------------------------------------------
# Quotas
# ---------------------------------------------------------------------------

class QuotaLimitUpdate(BaseModel):
    limit: Optional[int] = Field(None, ge=0, le=10**12)


@router.get("/quotas")
async def list_quotas(
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List every quota with the caller-tenant's current usage layered."""
    return await quota_service.list_tenant_quotas(current_user.tenant_id)


@router.get("/quotas/{key}")
async def get_one_quota(
    key: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return await quota_service.get_quota(current_user.tenant_id, key)


@router.put(
    "/quotas/{key}",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def set_quota_limit(
    key: str,
    body: QuotaLimitUpdate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        return await quota_service.set_tenant_limit(
            tenant_id=current_user.tenant_id, key=key, limit=body.limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post(
    "/quotas/{key}/reset",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def reset_quota_usage(
    key: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        return await quota_service.reset_usage(current_user.tenant_id, key)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# IP Policy
# ---------------------------------------------------------------------------

class IpRuleCreate(BaseModel):
    mode: str = Field(..., pattern="^(allow|deny)$")
    cidr: str = Field(..., min_length=1, max_length=64)
    label: str = Field("", max_length=200)
    priority: int = Field(100, ge=0, le=10000)
    is_active: bool = True


class IpRuleUpdate(BaseModel):
    mode: Optional[str] = Field(None, pattern="^(allow|deny)$")
    cidr: Optional[str] = Field(None, min_length=1, max_length=64)
    label: Optional[str] = Field(None, max_length=200)
    priority: Optional[int] = Field(None, ge=0, le=10000)
    is_active: Optional[bool] = None


@router.get("/security/ip-policies")
async def list_ip_rules(
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    return await ip_policy_service.list_rules(current_user.tenant_id)


@router.post(
    "/security/ip-policies",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def create_ip_rule(
    body: IpRuleCreate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        return await ip_policy_service.create_rule(
            tenant_id=current_user.tenant_id, **body.dict(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch(
    "/security/ip-policies/{rule_id}",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def patch_ip_rule(
    rule_id: str,
    body: IpRuleUpdate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    payload = {k: v for k, v in body.dict().items() if v is not None}
    try:
        out = await ip_policy_service.update_rule(
            tenant_id=current_user.tenant_id, rule_id=rule_id, **payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if out is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return out


@router.delete(
    "/security/ip-policies/{rule_id}",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def delete_ip_rule(
    rule_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    deleted = await ip_policy_service.delete_rule(
        tenant_id=current_user.tenant_id, rule_id=rule_id,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Rule not found")
    return {"status": "deleted", "id": rule_id}


@router.post("/security/ip-policies/evaluate")
async def evaluate_ip_rule(
    request: Request,
    body: Dict[str, Any] | None = None,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Diagnostic — evaluate an IP against the tenant's active rules."""
    ip = (body or {}).get("ip") if body else None
    if not ip:
        ip = request.client.host if request.client else "0.0.0.0"
    allowed, meta = await ip_policy_service.evaluate(
        tenant_id=current_user.tenant_id, ip=ip,
    )
    return {"ip": ip, "allowed": allowed, **meta}


# ---------------------------------------------------------------------------
# Password Policy
# ---------------------------------------------------------------------------

class PasswordPolicyUpdate(BaseModel):
    # Note: numeric ranges are validated/clamped at the service layer
    # (`password_policy_service.upsert_policy`) so out-of-range values are
    # silently clamped rather than rejected with 422 — keeps the API
    # forgiving for tenant-admin form submissions.
    min_length: Optional[int] = None
    require_uppercase: Optional[bool] = None
    require_lowercase: Optional[bool] = None
    require_digit: Optional[bool] = None
    require_special: Optional[bool] = None
    max_age_days: Optional[int] = None
    history_count: Optional[int] = None


class PasswordValidate(BaseModel):
    password: str = Field(..., min_length=1, max_length=512)


@router.get("/security/password-policy")
async def get_password_policy(
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return await password_policy_service.get_policy(current_user.tenant_id)


@router.put(
    "/security/password-policy",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def update_password_policy(
    body: PasswordPolicyUpdate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    payload = {k: v for k, v in body.dict().items() if v is not None}
    return await password_policy_service.upsert_policy(
        tenant_id=current_user.tenant_id, **payload,
    )


@router.post("/security/password-policy/validate")
async def validate_password_endpoint(
    body: PasswordValidate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    policy = await password_policy_service.get_policy(current_user.tenant_id)
    errors = password_policy_service.validate_password(policy, body.password)
    return {"valid": len(errors) == 0, "errors": errors, "policy": policy}


__all__ = ["router"]

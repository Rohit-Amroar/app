"""Unit tests for shared.services.tenant_scope helpers (Round 1 P0)."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from shared.services.tenant_scope import (
    get_authoritative_tenant_id,
    get_admin_authoritative_tenant_id,
)


def _user(tenant_id: str = "tenant-A", is_super_admin: bool = False, uid: str = "u1"):
    return SimpleNamespace(id=uid, tenant_id=tenant_id, is_super_admin=is_super_admin)


# --- strict helper ---------------------------------------------------------


@pytest.mark.asyncio
async def test_strict_returns_jwt_when_no_query():
    out = await get_authoritative_tenant_id(tenant_id=None, current_user=_user("tenant-A"))
    assert out == "tenant-A"


@pytest.mark.asyncio
async def test_strict_allows_matching_query():
    out = await get_authoritative_tenant_id(tenant_id="tenant-A", current_user=_user("tenant-A"))
    assert out == "tenant-A"


@pytest.mark.asyncio
async def test_strict_blocks_mismatched_query_for_regular_user():
    with pytest.raises(HTTPException) as ei:
        await get_authoritative_tenant_id(tenant_id="tenant-B", current_user=_user("tenant-A"))
    assert ei.value.status_code == 403


@pytest.mark.asyncio
async def test_strict_blocks_mismatched_query_even_for_super_admin():
    """Decision 4: strict helper never grants silent cross-tenant access."""
    user = _user("tenant-A", is_super_admin=True)
    with pytest.raises(HTTPException) as ei:
        await get_authoritative_tenant_id(tenant_id="tenant-B", current_user=user)
    assert ei.value.status_code == 403


@pytest.mark.asyncio
async def test_strict_rejects_user_without_tenant_id():
    user = SimpleNamespace(id="u1", tenant_id=None, is_super_admin=False)
    with pytest.raises(HTTPException) as ei:
        await get_authoritative_tenant_id(tenant_id=None, current_user=user)
    assert ei.value.status_code == 401


# --- admin helper ----------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_returns_jwt_when_no_override():
    out = await get_admin_authoritative_tenant_id(tenant_id=None, current_user=_user("tenant-A"))
    assert out == "tenant-A"


@pytest.mark.asyncio
async def test_admin_allows_super_admin_cross_tenant():
    user = _user("tenant-A", is_super_admin=True)
    out = await get_admin_authoritative_tenant_id(tenant_id="tenant-B", current_user=user)
    assert out == "tenant-B"


@pytest.mark.asyncio
async def test_admin_blocks_non_admin_cross_tenant():
    user = _user("tenant-A", is_super_admin=False)
    with pytest.raises(HTTPException) as ei:
        await get_admin_authoritative_tenant_id(tenant_id="tenant-B", current_user=user)
    assert ei.value.status_code == 403


@pytest.mark.asyncio
async def test_admin_matching_query_returns_same_tenant():
    user = _user("tenant-A", is_super_admin=True)
    out = await get_admin_authoritative_tenant_id(tenant_id="tenant-A", current_user=user)
    assert out == "tenant-A"

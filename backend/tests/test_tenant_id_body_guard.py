"""
Round 1 follow-up — Regression tests for Pydantic body-model `tenant_id`
tenant-isolation guards.

Covers the 6 endpoints where a `tenant_id` field lives on the request body:

  JWT-authenticated (CRM tenant super-admin: testuser@emergent.com):
    1. POST /api/crm-platform/activities        (CreateActivityRequest)
    2. POST /api/crm-platform/config            (CreateConfigRequest)
    3. POST /api/crm-platform/layouts           (CreateLayoutRequest)
    4. POST /api/crm-platform/initialize        (InitializeRequest)
    5. POST /api/crm-platform/global-id         (CreateGlobalIDRequest)

  API-key authenticated:
    6. POST /api/public/packages/create         (CreatePackageRequest)

For each endpoint we verify:

  A. Foreign tenant_id in body         -> 403 "Tenant scope mismatch"
  B. Matching tenant_id in body        -> no 403 (request accepted by guard)
  C. Omitted tenant_id in body         -> no 403 (guard derives from auth)

Note on "accepted by guard":
  Whether the request eventually succeeds (200/201) or fails with a 4xx/5xx
  further down the stack (missing object_type, db write error, etc.) is
  OUT OF SCOPE for this suite. The Round 1 contract is only that the
  body-tenant-override cannot escape the authoritative tenant scope.
  We therefore assert strictly: status != 403 when body tenant matches
  or is omitted.

Pre-existing known bug (main agent notes, out of scope):
  POST /api/crm-platform/activities with a valid payload may 500 from
  ActivityService.create_activity (ObjectId mutation).  The 403 guard
  fires BEFORE the service call, so the foreign-tenant assertion is
  unaffected.
"""

import os
from pathlib import Path
from typing import Optional

import pytest
import requests


# ── Backend URL (from frontend .env, per environment contract) ──
def _load_backend_url() -> str:
    val = os.environ.get("REACT_APP_BACKEND_URL")
    if val:
        return val.rstrip("/")
    env_path = Path("/app/frontend/.env")
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.startswith("REACT_APP_BACKEND_URL="):
                return line.split("=", 1)[1].strip().rstrip("/")
    raise RuntimeError("REACT_APP_BACKEND_URL must be set")


BASE_URL = _load_backend_url()

# Known tenants (from /app/memory/test_credentials.md)
CRM_TENANT_ID = "69f7f663-a2ba-4dd6-8cc7-97b235781dc9"       # testuser@emergent.com
DOCFLOW_TENANT_ID = "29f1108a-efea-4785-b227-cab900b52624"   # employee@democorp.com
FOREIGN_TENANT_ID = DOCFLOW_TENANT_ID  # any id != CRM_TENANT_ID works


# ── Auth fixtures ──
def _login(email: str, password: str) -> Optional[str]:
    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": email, "password": password},
        timeout=60,
    )
    if r.status_code != 200:
        return None
    data = r.json()
    return data.get("access_token") or data.get("token")


@pytest.fixture(scope="module")
def crm_token() -> str:
    token = _login("testuser@emergent.com", "Test123!")
    if not token:
        pytest.skip("CRM super-admin login failed — cannot run body-tenant guard tests")
    return token


@pytest.fixture(scope="module")
def crm_headers(crm_token) -> dict:
    return {"Authorization": f"Bearer {crm_token}", "Content-Type": "application/json"}


# ── JWT-guarded endpoints: one parametric test each ──
#
# For each endpoint we need a minimal VALID body shape (so only the
# tenant_id guard can reject, not Pydantic schema validation).

CRM_ENDPOINT_MATRIX = [
    # (label, path, body_without_tenant_id) — each body is schema-valid so
    # only the tenant guard can return 403 (Pydantic 422 would mask the guard).
    (
        "activities",
        "/api/crm-platform/activities",
        {
            "object_type": "contact",
            "record_id": "00000000-0000-0000-0000-000000000000",
            "type": "call",
            "subject": "TEST_tenant_guard_note",
            "description": "tenant-body-guard regression",
            "activity_date": "2026-01-01T00:00:00Z",
        },
    ),
    (
        "config",
        "/api/crm-platform/config",
        {
            "object_type_id": "00000000-0000-0000-0000-000000000000",
            "fields": [],
        },
    ),
    (
        "layouts",
        "/api/crm-platform/layouts",
        {
            "name": "TEST_tenant_guard_layout",
            "object_type_id": "00000000-0000-0000-0000-000000000000",
            "tabs": [],
            "is_default": False,
        },
    ),
    (
        "initialize",
        "/api/crm-platform/initialize",
        {},  # InitializeRequest has only optional fields besides tenant_id
    ),
    (
        "global-id",
        "/api/crm-platform/global-id",
        {
            "object_type": "contact",
        },
    ),
]


@pytest.mark.parametrize("label,path,body", CRM_ENDPOINT_MATRIX, ids=[m[0] for m in CRM_ENDPOINT_MATRIX])
def test_foreign_body_tenant_id_rejected_403(crm_headers, label, path, body):
    """
    A: Passing FOREIGN_TENANT_ID in the body must return 403
       with detail 'Tenant scope mismatch'.
    """
    payload = {**body, "tenant_id": FOREIGN_TENANT_ID}
    r = requests.post(f"{BASE_URL}{path}", json=payload, headers=crm_headers, timeout=60)
    assert r.status_code == 403, (
        f"[{label}] expected 403 for foreign tenant body, "
        f"got {r.status_code}: {r.text[:300]}"
    )
    # Detail may be str or nested; accept either exact match.
    detail = ""
    try:
        detail = str(r.json().get("detail", ""))
    except Exception:
        detail = r.text
    assert "Tenant scope mismatch" in detail, (
        f"[{label}] expected 'Tenant scope mismatch' in detail, got: {detail[:200]}"
    )


@pytest.mark.parametrize("label,path,body", CRM_ENDPOINT_MATRIX, ids=[m[0] for m in CRM_ENDPOINT_MATRIX])
def test_matching_body_tenant_id_passes_guard(crm_headers, label, path, body):
    """
    B: Passing CRM_TENANT_ID (matches JWT) in body must NOT 403.
       The guard must accept; downstream success/failure is out of scope.
    """
    payload = {**body, "tenant_id": CRM_TENANT_ID}
    r = requests.post(f"{BASE_URL}{path}", json=payload, headers=crm_headers, timeout=60)
    assert r.status_code != 403, (
        f"[{label}] guard wrongly rejected matching body tenant_id "
        f"({r.status_code}): {r.text[:300]}"
    )


@pytest.mark.parametrize("label,path,body", CRM_ENDPOINT_MATRIX, ids=[m[0] for m in CRM_ENDPOINT_MATRIX])
def test_omitted_body_tenant_id_passes_guard(crm_headers, label, path, body):
    """
    C: Omitting tenant_id from body must NOT 403 (backwards compat).
    """
    payload = dict(body)
    payload.pop("tenant_id", None)
    r = requests.post(f"{BASE_URL}{path}", json=payload, headers=crm_headers, timeout=60)
    assert r.status_code != 403, (
        f"[{label}] guard wrongly rejected body with no tenant_id "
        f"({r.status_code}): {r.text[:300]}"
    )


# ── Public API-key endpoint: /api/public/packages/create ──
#
# Requires a live API key bound to CRM_TENANT_ID. We generate one via the
# admin-JWT endpoint POST /api/public/packages/api-keys/generate, which
# uses the caller's JWT tenant as the key tenant.

@pytest.fixture(scope="module")
def crm_api_key(crm_headers) -> str:
    r = requests.post(
        f"{BASE_URL}/api/public/packages/api-keys/generate",
        json={"name": "TEST_tenant_body_guard_key"},
        headers=crm_headers,
        timeout=60,
    )
    if r.status_code != 200:
        pytest.skip(
            f"Could not generate DocFlow API key for CRM tenant "
            f"(status={r.status_code}, body={r.text[:200]}); "
            f"skipping public/packages/create guard tests."
        )
    data = r.json()
    key = data.get("api_key")
    if not key:
        pytest.skip("API key generation returned no 'api_key' field")
    return key


def _api_key_headers(key: str) -> dict:
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _package_body(extra: dict) -> dict:
    base = {
        "package_name": "TEST_tenant_body_guard_pkg",
        "templates": [{"template_id": "00000000-0000-0000-0000-000000000000"}],
        "routing_mode": "sequential",
        "delivery_mode": "email",
        "recipients": [],
    }
    base.update(extra)
    return base


def test_public_create_package_foreign_body_tenant_rejected_403(crm_api_key):
    """
    A (public API): foreign body tenant_id -> 403 'Tenant scope mismatch'.
    """
    headers = _api_key_headers(crm_api_key)
    payload = _package_body({"tenant_id": FOREIGN_TENANT_ID})
    r = requests.post(
        f"{BASE_URL}/api/public/packages/create",
        json=payload, headers=headers, timeout=60,
    )
    assert r.status_code == 403, (
        f"public/packages/create: expected 403 for foreign tenant, "
        f"got {r.status_code}: {r.text[:300]}"
    )
    try:
        detail = str(r.json().get("detail", ""))
    except Exception:
        detail = r.text
    assert "Tenant scope mismatch" in detail, (
        f"public/packages/create: expected 'Tenant scope mismatch', got: {detail[:200]}"
    )


def test_public_create_package_matching_body_tenant_passes_guard(crm_api_key):
    """
    B (public API): matching body tenant_id must NOT 403.
    """
    headers = _api_key_headers(crm_api_key)
    payload = _package_body({"tenant_id": CRM_TENANT_ID})
    r = requests.post(
        f"{BASE_URL}/api/public/packages/create",
        json=payload, headers=headers, timeout=60,
    )
    assert r.status_code != 403, (
        f"public/packages/create: guard wrongly rejected matching tenant "
        f"({r.status_code}): {r.text[:300]}"
    )


def test_public_create_package_omitted_body_tenant_passes_guard(crm_api_key):
    """
    C (public API): omitted tenant_id must NOT 403.
    """
    headers = _api_key_headers(crm_api_key)
    payload = _package_body({})  # no tenant_id
    r = requests.post(
        f"{BASE_URL}/api/public/packages/create",
        json=payload, headers=headers, timeout=60,
    )
    assert r.status_code != 403, (
        f"public/packages/create: guard wrongly rejected body with no tenant_id "
        f"({r.status_code}): {r.text[:300]}"
    )

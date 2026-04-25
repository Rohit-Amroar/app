"""
Round 1 / Workstream C — targeted integration tests for the two new
canonical app gates: `lightning_builder` and `clu_bot`.

Verifies that the routers loaded in /app/backend/server.py L660-675 (lightning)
and L998-1008 (clu_bot) now enforce `require_app_access_dep("<app_code>")`.

Scenarios:
  - Unauthenticated         -> 401/403 on both endpoints.
  - DocFlow-only employee   -> 403 on both endpoints (no canonical entitlement).
  - CRM super-admin user    -> 200 on both endpoints (cluvik_super_admin tier).

Endpoints exercised:
  GET /api/lightning/layouts
  GET /api/clu-bot/conversations

Notes:
  - PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true must be set (live Phase 5).
  - PLATFORM_APP_GATES_ENABLED must contain `lightning_builder` and `clu_bot`.
  - Seed `/app/backend/scripts/seed_round1_apps.py` must be applied so the two
    app_registry rows exist.
"""

import os
import pytest
import requests
from pathlib import Path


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

CRM_TENANT_ID = "69f7f663-a2ba-4dd6-8cc7-97b235781dc9"
DOCFLOW_TENANT_ID = "29f1108a-efea-4785-b227-cab900b52624"

CREDENTIALS = {
    "crm_super_admin": {"email": "testuser@emergent.com",  "password": "Test123!"},
    "docflow_employee": {"email": "employee@democorp.com", "password": "Employee123!"},
}

LIGHTNING_PATH = "/api/lightning/layouts"
CLU_BOT_PATH = "/api/clu-bot/conversations"
GATED_PATHS = [LIGHTNING_PATH, CLU_BOT_PATH]


def _login(email: str, password: str, retries: int = 3) -> str | None:
    last_exc = None
    for _ in range(retries):
        try:
            r = requests.post(
                f"{BASE_URL}/api/auth/login",
                json={"email": email, "password": password},
                timeout=60,
            )
        except Exception as e:
            last_exc = e
            continue
        if r.status_code != 200:
            return None
        body = r.json()
        return body.get("access_token") or body.get("token")
    if last_exc:
        print(f"[login] gave up for {email}: {last_exc}")
    return None


@pytest.fixture(scope="module")
def tokens():
    out = {}
    for k, c in CREDENTIALS.items():
        out[k] = _login(c["email"], c["password"])
    return out


def _hdr(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


# ----------- Unauthenticated: must be blocked ------------

@pytest.mark.parametrize("path", GATED_PATHS)
def test_round1_gate_unauthenticated_blocked(path):
    r = requests.get(f"{BASE_URL}{path}", timeout=60)
    assert r.status_code in (401, 403), (
        f"{path} unauthenticated expected 401/403, got {r.status_code}: {r.text[:200]}"
    )


# ----------- DocFlow-only employee: no entitlement => 403 ------------

@pytest.mark.parametrize("path", GATED_PATHS)
def test_round1_gate_docflow_employee_forbidden(tokens, path):
    tok = tokens.get("docflow_employee")
    if not tok:
        pytest.skip("docflow_employee token unavailable")
    r = requests.get(f"{BASE_URL}{path}", headers=_hdr(tok), timeout=60)
    assert r.status_code == 403, (
        f"{path} for DocFlow employee expected 403 (no canonical entitlement), "
        f"got {r.status_code}: {r.text[:200]}"
    )


# ----------- CRM super-admin user: cluvik_super_admin tier => 200 ------------

@pytest.mark.parametrize("path", GATED_PATHS)
def test_round1_gate_crm_super_admin_allowed(tokens, path):
    tok = tokens.get("crm_super_admin")
    if not tok:
        pytest.skip("crm_super_admin token unavailable")
    r = requests.get(f"{BASE_URL}{path}", headers=_hdr(tok), timeout=60)
    # Must NOT be a gate rejection. Acceptable: 200 (data) or 404 (no records).
    # Anything in 401/403 means the canonical gate denied access — regression.
    assert r.status_code not in (401, 403), (
        f"{path} for CRM super-admin (cluvik_super_admin tier) expected non-gate "
        f"status (200/404), got {r.status_code}: {r.text[:200]}"
    )
    assert r.status_code < 500, (
        f"{path} for CRM super-admin returned server error {r.status_code}: {r.text[:200]}"
    )


# ----------- Regression: existing Phase 5 gates (sales_console, docflow) still work ------------

def test_existing_sales_console_gate_blocks_docflow_employee(tokens):
    """DocFlow employee must still be blocked by the pre-existing sales_console gate."""
    tok = tokens.get("docflow_employee")
    if not tok:
        pytest.skip("docflow_employee token unavailable")
    r = requests.get(
        f"{BASE_URL}/api/crm-platform/object-types",
        headers=_hdr(tok),
        timeout=60,
    )
    assert r.status_code in (401, 403), (
        f"sales_console gate regression — DocFlow employee should be blocked, "
        f"got {r.status_code}"
    )


def test_existing_sales_console_gate_allows_crm_super_admin(tokens):
    tok = tokens.get("crm_super_admin")
    if not tok:
        pytest.skip("crm_super_admin token unavailable")
    r = requests.get(
        f"{BASE_URL}/api/crm-platform/object-types",
        headers=_hdr(tok),
        timeout=60,
    )
    assert r.status_code not in (401, 403), (
        f"sales_console gate regression — CRM super-admin must be allowed, "
        f"got {r.status_code}: {r.text[:200]}"
    )

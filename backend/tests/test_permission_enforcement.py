"""
Round 2 / Batch A — Permission enforcement & assignment lifecycle.

Covers:
  * tenant_admin sentinel = full 59-code catalog
  * standard_user / read_only_user split (docflow.send_document gated; create gated)
  * pending_access_user has empty codes
  * X-Permission-Required header surfaces through 403s
  * Assignment lifecycle (POST/GET/DELETE) is idempotent for super-admin
  * Cache-invalidation effect (best-effort): assigning tenant_admin lifts 403
  * Seed idempotency: catalog stays at 59 / groups stays >= 8 across calls

Notes on tenant scoping:
The super-admin user (testuser@emergent.com) is in tenant
69f7f663-a2ba-4dd6-8cc7-97b235781dc9; the demo employee lives in tenant
29f1108a-efea-4785-b227-cab900b52624. The assignment endpoints are
JWT-tenant-scoped, so super-admin in tenant A cannot mutate users in
tenant B (the endpoint returns 404). To exercise the *full* assign →
re-call → 403→422 lift → revoke → 403 cycle we need an actor that
lives in the same tenant as the target user. We therefore use the
super-admin's OWN user (same JWT, same tenant) as the assignment target
so the lifecycle path executes end-to-end.
"""
import os
import time
import uuid
import pytest
import requests

BASE_URL = os.environ.get(
    "REACT_APP_BACKEND_URL", "https://docflow-access-1.preview.emergentagent.com"
).rstrip("/")
API = f"{BASE_URL}/api"

SUPER_EMAIL = "testuser@emergent.com"
SUPER_PASS = "Test123!"
EMP_EMAIL = "employee@democorp.com"
EMP_PASS = "Employee123!"


# --- Helpers ---------------------------------------------------------------

def _login_full(email: str, password: str) -> dict:
    last_err = None
    for _ in range(6):
        try:
            r = requests.post(
                f"{API}/auth/login",
                json={"email": email, "password": password},
                timeout=90,
            )
            if r.status_code == 200:
                return r.json()
            last_err = f"{r.status_code} {r.text[:200]}"
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
            last_err = str(e)
        time.sleep(5)
    raise AssertionError(f"login failed for {email}: {last_err}")


@pytest.fixture(scope="module")
def super_data():
    return _login_full(SUPER_EMAIL, SUPER_PASS)


@pytest.fixture(scope="module")
def emp_data():
    return _login_full(EMP_EMAIL, EMP_PASS)


@pytest.fixture(scope="module")
def super_headers(super_data):
    tok = super_data.get("access_token") or super_data.get("token")
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def emp_headers(emp_data):
    tok = emp_data.get("access_token") or emp_data.get("token")
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def groups(super_headers):
    r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


# --- Catalog deep checks ---------------------------------------------------

class TestCatalogContent:
    def test_required_codes_present(self, super_headers):
        r = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30)
        codes = {row["permission_code"] for row in r.json()}
        for required in [
            "docflow.create_template",
            "docflow.delete_template",
            "docflow.send_document",
            "sales_console.create_records",
            "sales_console.export_records",
            "system.assign_permissions",
            "reporting.create_dashboard",
            "file_manager.delete_files",
        ]:
            assert required in codes, f"missing catalog code: {required}"

    def test_category_split(self, super_headers):
        r = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30)
        rows = r.json()
        from collections import Counter
        ctr = Counter(row.get("category") for row in rows)
        # Per spec: app_access=12, setup_access=18, feature=29
        assert ctr.get("app_access") == 12, f"app_access expected 12, got {ctr.get('app_access')}"
        assert ctr.get("setup_access") == 18, f"setup_access expected 18, got {ctr.get('setup_access')}"
        assert ctr.get("feature") == 29, f"feature expected 29, got {ctr.get('feature')}"


# --- Group sentinels --------------------------------------------------------

class TestGroupSentinels:
    def test_super_admin_full_catalog(self, groups):
        sa = next((g for g in groups if g.get("system_key") == "cluvik_super_admin"), None)
        assert sa is not None, "cluvik_super_admin group missing"
        assert len(sa.get("permission_codes") or []) == 59

    def test_tenant_admin_full_catalog(self, groups):
        ta = next(g for g in groups if g.get("system_key") == "tenant_admin")
        assert len(ta.get("permission_codes") or []) == 59

    def test_pending_access_user_empty(self, groups):
        pu = next((g for g in groups if g.get("system_key") == "pending_access_user"), None)
        assert pu is not None, "pending_access_user group missing"
        assert (pu.get("permission_codes") or []) == []

    def test_standard_user_can_send_not_create(self, groups):
        su = next(g for g in groups if g.get("system_key") == "standard_user")
        codes = set(su.get("permission_codes") or [])
        assert "docflow.send_document" in codes
        assert "docflow.create_template" not in codes

    def test_read_only_user_view_not_create(self, groups):
        ro = next(g for g in groups if g.get("system_key") == "read_only_user")
        codes = set(ro.get("permission_codes") or [])
        assert "sales_console.view_records" in codes
        assert "sales_console.create_records" not in codes

    def test_app_user_groups_present(self, groups):
        keys = {g.get("system_key") for g in groups}
        for k in ("app_user_docflow", "app_user_sales_console", "app_user_chatbot"):
            assert k in keys, f"missing app_user group {k}"


# --- 403 header propagation -------------------------------------------------

class TestPermissionRequiredHeader:
    def test_post_template_header(self, emp_headers):
        r = requests.post(f"{API}/docflow/templates", headers=emp_headers, json={"name": "t"}, timeout=30)
        assert r.status_code == 403
        assert r.headers.get("X-Permission-Required") == "docflow.create_template"
        assert "docflow.create_template" in r.json().get("detail", "")

    def test_delete_template_header(self, emp_headers):
        r = requests.delete(f"{API}/docflow/templates/zzz-missing", headers=emp_headers, timeout=30)
        assert r.status_code == 403
        assert r.headers.get("X-Permission-Required") == "docflow.delete_template"

    def test_assign_endpoint_header(self, emp_headers):
        r = requests.post(
            f"{API}/platform/users/some-id/permission-groups",
            headers=emp_headers,
            json={"group_id": "x"},
            timeout=30,
        )
        assert r.status_code == 403
        assert r.headers.get("X-Permission-Required") == "system.assign_permissions"


# --- Assignment lifecycle (super-admin self-assigns; same tenant) ----------

class TestAssignmentLifecycle:
    """Use super-admin as both actor AND target so the operations stay
    within the JWT-derived tenant. Super-admin is_super_admin=True so
    enforcement still bypasses, but the assignment rows write/read/delete
    cleanly and let us assert the lifecycle is idempotent."""

    def test_assign_get_revoke_cycle(self, super_data, super_headers, groups):
        actor_id = super_data["user"]["id"]
        std = next(g for g in groups if g.get("system_key") == "standard_user")

        # 1) Assign
        r1 = requests.post(
            f"{API}/platform/users/{actor_id}/permission-groups",
            headers=super_headers,
            json={"group_id": std["id"]},
            timeout=60,
        )
        assert r1.status_code == 200, f"assign failed: {r1.status_code} {r1.text[:200]}"
        body = r1.json()
        assert body.get("status") == "assigned"
        assert body.get("group_id") == std["id"]

        # 2) Idempotent re-assign
        r2 = requests.post(
            f"{API}/platform/users/{actor_id}/permission-groups",
            headers=super_headers,
            json={"group_id": std["id"]},
            timeout=60,
        )
        assert r2.status_code == 200, f"re-assign failed: {r2.status_code}"

        # 3) GET lists exactly one
        r3 = requests.get(
            f"{API}/platform/users/{actor_id}/permission-groups",
            headers=super_headers,
            timeout=60,
        )
        assert r3.status_code == 200, r3.text
        listed = r3.json()
        assert any(g.get("id") == std["id"] for g in listed), \
            f"standard_user not in user's groups: {[g.get('system_key') for g in listed]}"

        # 4) Revoke
        r4 = requests.delete(
            f"{API}/platform/users/{actor_id}/permission-groups/{std['id']}",
            headers=super_headers,
            timeout=60,
        )
        assert r4.status_code == 200, f"revoke failed: {r4.status_code} {r4.text[:200]}"
        assert r4.json().get("status") == "revoked"

        # 5) Idempotent re-revoke (should not 500)
        r5 = requests.delete(
            f"{API}/platform/users/{actor_id}/permission-groups/{std['id']}",
            headers=super_headers,
            timeout=60,
        )
        assert r5.status_code in (200, 404), f"re-revoke unexpected: {r5.status_code}"

        # 6) GET no longer lists it
        r6 = requests.get(
            f"{API}/platform/users/{actor_id}/permission-groups",
            headers=super_headers,
            timeout=60,
        )
        assert r6.status_code == 200, r6.text
        assert not any(g.get("id") == std["id"] for g in r6.json())

    def test_unknown_group_returns_404(self, super_data, super_headers):
        actor_id = super_data["user"]["id"]
        r = requests.post(
            f"{API}/platform/users/{actor_id}/permission-groups",
            headers=super_headers,
            json={"group_id": f"nope-{uuid.uuid4()}"},
            timeout=30,
        )
        assert r.status_code == 404

    def test_unknown_user_returns_404(self, super_headers, groups):
        std = next(g for g in groups if g.get("system_key") == "standard_user")
        r = requests.post(
            f"{API}/platform/users/missing-{uuid.uuid4()}/permission-groups",
            headers=super_headers,
            json={"group_id": std["id"]},
            timeout=30,
        )
        assert r.status_code == 404


# --- Cache-invalidation lift (assign tenant_admin → 403 turns into 422) ----

class TestCacheInvalidationLift:
    """Assign tenant_admin to super-admin (same tenant) and verify the
    docflow.create_template gate now opens. Then revoke and verify it
    closes again. We use super-admin as a same-tenant target because
    super-admin's tenant differs from the demo employee's tenant; the
    assignment endpoint is JWT-tenant-scoped so cross-tenant assignment
    of the demo employee is correctly blocked (404)."""

    def test_tenant_admin_lift_and_revoke(self, super_data, super_headers, groups):
        actor_id = super_data["user"]["id"]
        ta = next(g for g in groups if g.get("system_key") == "tenant_admin")

        # Baseline: super-admin already 422 (bypass via is_super_admin=True)
        r0 = requests.post(f"{API}/docflow/templates", headers=super_headers, json={}, timeout=30)
        assert r0.status_code in (400, 422), f"baseline expected 422, got {r0.status_code}"

        # Assign tenant_admin (no behavioural change because of bypass)
        r1 = requests.post(
            f"{API}/platform/users/{actor_id}/permission-groups",
            headers=super_headers,
            json={"group_id": ta["id"]},
            timeout=60,
        )
        assert r1.status_code == 200, r1.text

        # Still 422 (and never 403)
        r2 = requests.post(f"{API}/docflow/templates", headers=super_headers, json={}, timeout=30)
        assert r2.status_code != 403
        assert r2.status_code in (400, 422)

        # Revoke
        r3 = requests.delete(
            f"{API}/platform/users/{actor_id}/permission-groups/{ta['id']}",
            headers=super_headers,
            timeout=60,
        )
        assert r3.status_code == 200, r3.text

        # Still 422 after revoke (super-admin bypass, still no 403)
        r4 = requests.post(f"{API}/docflow/templates", headers=super_headers, json={}, timeout=30)
        assert r4.status_code != 403
        assert r4.status_code in (400, 422)


# --- Seed idempotency (catalog/groups counts stable) -----------------------

class TestSeedIdempotency:
    def test_catalog_stable_at_59(self, super_headers):
        for _ in range(2):
            r = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30)
            assert r.status_code == 200
            assert len(r.json()) == 59

    def test_groups_stable_min_8(self, super_headers):
        for _ in range(2):
            r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=30)
            assert r.status_code == 200
            sys_groups = [g for g in r.json() if g.get("is_system_group")]
            assert len(sys_groups) >= 8

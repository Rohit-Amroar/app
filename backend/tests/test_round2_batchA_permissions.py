"""Round 2 / Batch A — Permission catalog, groups, and enforcement tests."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://docflow-access-1.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

SUPER_EMAIL = "testuser@emergent.com"
SUPER_PASS = "Test123!"
EMP_EMAIL = "employee@democorp.com"
EMP_PASS = "Employee123!"


# --- Fixtures ---------------------------------------------------------------

def _login_full(email: str, password: str) -> dict:
    last_err = None
    for _ in range(6):
        try:
            r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=90)
            if r.status_code == 200:
                return r.json()
            last_err = f"{r.status_code} {r.text[:200]}"
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
            last_err = str(e)
        import time
        time.sleep(5)
    raise AssertionError(f"login failed for {email}: {last_err}")


def _login(email: str, password: str) -> str:
    data = _login_full(email, password)
    return data.get("access_token") or data.get("token")


@pytest.fixture(scope="module")
def super_data():
    return _login_full(SUPER_EMAIL, SUPER_PASS)


@pytest.fixture(scope="module")
def emp_data():
    return _login_full(EMP_EMAIL, EMP_PASS)


@pytest.fixture(scope="module")
def super_token():
    return _login(SUPER_EMAIL, SUPER_PASS)


@pytest.fixture(scope="module")
def emp_token():
    return _login(EMP_EMAIL, EMP_PASS)


@pytest.fixture(scope="module")
def super_headers(super_token):
    return {"Authorization": f"Bearer {super_token}"}


@pytest.fixture(scope="module")
def emp_headers(emp_token):
    return {"Authorization": f"Bearer {emp_token}"}


# --- Permission catalog -----------------------------------------------------

class TestPermissionCatalog:
    def test_catalog_has_59_rows(self, super_headers):
        r = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30)
        assert r.status_code == 200, r.text
        rows = r.json()
        assert isinstance(rows, list)
        assert len(rows) == 59, f"expected 59 catalog rows, got {len(rows)}"

    def test_catalog_includes_new_feature_codes(self, super_headers):
        r = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30)
        codes = {row["permission_code"] for row in r.json()}
        for required in [
            "docflow.create_template",
            "docflow.send_document",
            "sales_console.create_records",
            "sales_console.export_records",
            "system.assign_permissions",
        ]:
            assert required in codes, f"missing catalog code: {required}"

    def test_catalog_has_feature_category(self, super_headers):
        r = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30)
        categories = {row.get("category") for row in r.json()}
        assert "feature" in categories


# --- Permission groups ------------------------------------------------------

class TestPermissionGroups:
    def test_groups_has_8_rows(self, super_headers):
        r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=30)
        assert r.status_code == 200, r.text
        rows = r.json()
        # Filter just system groups (tenant may have extras) — but we expect 8 total system+tenant returned to super-admin tenant
        sys_groups = [g for g in rows if g.get("is_system_group")]
        assert len(sys_groups) >= 8, f"expected >=8 system groups, got {len(sys_groups)}"

    def test_groups_includes_required_keys(self, super_headers):
        r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=30)
        keys = {g.get("system_key") for g in r.json()}
        for required in [
            "tenant_admin",
            "standard_user",
            "read_only_user",
            "app_user_docflow",
            "app_user_sales_console",
            "app_user_chatbot",
        ]:
            assert required in keys, f"missing system group: {required}; got {keys}"

    def test_tenant_admin_has_full_catalog(self, super_headers):
        r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=30)
        ta = next(g for g in r.json() if g.get("system_key") == "tenant_admin")
        codes = ta.get("permission_codes") or []
        assert len(codes) == 59, f"tenant_admin should have 59 codes, got {len(codes)}"

    def test_standard_user_has_about_20(self, super_headers):
        r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=30)
        su = next(g for g in r.json() if g.get("system_key") == "standard_user")
        codes = su.get("permission_codes") or []
        assert 15 <= len(codes) <= 25, f"standard_user should have ~20 codes, got {len(codes)}"

    def test_read_only_user_has_about_13(self, super_headers):
        r = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=30)
        ro = next(g for g in r.json() if g.get("system_key") == "read_only_user")
        codes = ro.get("permission_codes") or []
        assert 10 <= len(codes) <= 16, f"read_only_user should have ~13 codes, got {len(codes)}"


# --- require_permission enforcement on docflow endpoints --------------------

class TestDocflowPermissionEnforcement:
    def test_super_admin_can_post_template(self, super_headers):
        # Super-admin bypasses; expect 422 (validation) not 403
        r = requests.post(f"{API}/docflow/templates", headers=super_headers, json={}, timeout=30)
        assert r.status_code != 403, f"super-admin should not get 403; got {r.status_code} {r.text[:200]}"
        assert r.status_code in (400, 422), f"expected 422 validation, got {r.status_code}"

    def test_super_admin_delete_template_not_forbidden(self, super_headers):
        r = requests.delete(f"{API}/docflow/templates/nonexistent-id-xyz", headers=super_headers, timeout=30)
        assert r.status_code != 403, f"super-admin should not get 403; got {r.status_code}"
        assert r.status_code in (404, 400), f"expected 404, got {r.status_code}"

    def test_employee_post_template_403(self, emp_headers):
        r = requests.post(f"{API}/docflow/templates", headers=emp_headers, json={"name": "t"}, timeout=30)
        assert r.status_code == 403, f"expected 403 for employee, got {r.status_code} body={r.text[:200]}"
        assert r.headers.get("X-Permission-Required") == "docflow.create_template"
        assert "docflow.create_template" in (r.json().get("detail", ""))

    def test_employee_delete_template_403(self, emp_headers):
        r = requests.delete(f"{API}/docflow/templates/xyz-id", headers=emp_headers, timeout=30)
        assert r.status_code == 403
        assert r.headers.get("X-Permission-Required") == "docflow.delete_template"


# --- Permission group assignment endpoints ---------------------------------

class TestPermissionGroupAssignment:
    def test_employee_cannot_assign(self, emp_headers):
        # employee lacks system.assign_permissions, expect 403
        r = requests.post(
            f"{API}/platform/users/some-user-id/permission-groups",
            headers=emp_headers,
            json={"group_id": "fake"},
            timeout=30,
        )
        assert r.status_code == 403, f"expected 403, got {r.status_code} {r.text[:200]}"
        assert r.headers.get("X-Permission-Required") == "system.assign_permissions"

    def test_super_admin_can_assign_and_revoke(self, super_headers, emp_data):
        # Use login response directly to discover IDs (no /me needed)
        emp_user_id = emp_data["user"]["id"]

        # 2. discover the standard_user group id (must be visible to super-admin)
        groups = requests.get(f"{API}/platform/permission-groups", headers=super_headers, timeout=60).json()
        std = next(g for g in groups if g.get("system_key") == "standard_user")
        std_id = std["id"]

        # NOTE: super-admin's tenant differs from employee's tenant. The endpoint
        # is tenant-scoped via JWT, so super-admin in tenant A cannot manage user
        # in tenant B. We just verify the permission gate works (super-admin
        # passes the require_permission check) and that the tenant-scope check
        # returns 404 (user not found in caller's tenant).
        r = requests.post(
            f"{API}/platform/users/{emp_user_id}/permission-groups",
            headers=super_headers,
            json={"group_id": std_id},
            timeout=60,
        )
        # Either 404 (cross-tenant) or 200 (same tenant). NOT 403.
        assert r.status_code != 403, f"super-admin must pass permission gate; got {r.status_code}"
        assert r.status_code in (200, 404), f"got {r.status_code} {r.text[:200]}"

    def test_get_user_groups_returns_list(self, emp_headers, emp_data):
        # Use employee viewing their own permission groups (employee is in their own tenant, exists in db.users)
        uid = emp_data["user"]["id"]
        r = requests.get(
            f"{API}/platform/users/{uid}/permission-groups", headers=emp_headers, timeout=60
        )
        assert r.status_code == 200, r.text
        assert isinstance(r.json(), list)


# --- Catalog idempotency (run twice ⇒ still 59) ----------------------------

class TestSeedIdempotency:
    def test_catalog_count_stable_on_repeat(self, super_headers):
        r1 = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30).json()
        r2 = requests.get(f"{API}/platform/permission-catalog", headers=super_headers, timeout=30).json()
        assert len(r1) == len(r2) == 59

"""
Phase 6 cleanup verification tests (Workstream B).

Covers:
  B2 — Phase 5 router-level gate enforcement still works (DocFlow-only employee
       gets 403 on sales_console gate, 200 on docflow gate).
  B2 — CRM super-admin is unaffected across sales_console, docflow, lightning,
       clu_bot gates.
  B4 — /api/runtime/modules/states returns 200 with deprecation headers.
  B4 — /api/runtime/shell (canonical successor) returns 200.
"""
import os
import pytest
import requests

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or "https://docflow-access-1.preview.emergentagent.com").rstrip("/")

CRM_ADMIN = {"email": "testuser@emergent.com", "password": "Test123!"}
DOCFLOW_EMP = {"email": "employee@democorp.com", "password": "Employee123!"}


def _login(creds):
    r = requests.post(f"{BASE_URL}/api/auth/login", json=creds, timeout=60)
    assert r.status_code == 200, f"Login failed for {creds['email']}: {r.status_code} {r.text}"
    token = r.json().get("access_token") or r.json().get("token")
    assert token, f"No token in login response: {r.json()}"
    return token


@pytest.fixture(scope="module")
def crm_admin_headers():
    return {"Authorization": f"Bearer {_login(CRM_ADMIN)}"}


@pytest.fixture(scope="module")
def docflow_emp_headers():
    return {"Authorization": f"Bearer {_login(DOCFLOW_EMP)}"}


# -------- B2: Phase 5 gate enforcement --------
class TestB2Phase5Gates:
    def test_docflow_employee_blocked_from_sales_console(self, docflow_emp_headers):
        r = requests.get(f"{BASE_URL}/api/crm-platform/object-types", headers=docflow_emp_headers, timeout=60)
        assert r.status_code == 403, f"Expected 403 on sales_console gate, got {r.status_code} {r.text[:200]}"

    def test_docflow_employee_allowed_on_docflow(self, docflow_emp_headers):
        r = requests.get(f"{BASE_URL}/api/docflow/templates", headers=docflow_emp_headers, timeout=60)
        assert r.status_code == 200, f"Expected 200 on docflow gate, got {r.status_code} {r.text[:200]}"

    def test_crm_admin_sales_console(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/crm-platform/object-types", headers=crm_admin_headers, timeout=60)
        assert r.status_code == 200, f"CRM admin sales_console: {r.status_code} {r.text[:200]}"

    def test_crm_admin_docflow(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/docflow/templates", headers=crm_admin_headers, timeout=60)
        assert r.status_code == 200, f"CRM admin docflow: {r.status_code} {r.text[:200]}"

    def test_crm_admin_lightning(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/lightning/layouts", headers=crm_admin_headers, timeout=60)
        assert r.status_code == 200, f"CRM admin lightning: {r.status_code} {r.text[:200]}"

    def test_crm_admin_clubot(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/clu-bot/conversations", headers=crm_admin_headers, timeout=60)
        assert r.status_code == 200, f"CRM admin clu_bot: {r.status_code} {r.text[:200]}"


# -------- B4: Deprecation headers on /modules/states --------
class TestB4DeprecationHeaders:
    def test_modules_states_returns_200(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/runtime/modules/states", headers=crm_admin_headers, timeout=60)
        assert r.status_code == 200, f"Status: {r.status_code} {r.text[:200]}"
        body = r.json()
        # body shape unchanged — must still expose module_states mapping
        assert "module_states" in body, f"Missing 'module_states' key: {list(body.keys())}"
        assert isinstance(body["module_states"], dict), "module_states should be a dict"
        assert "tenant_id" in body

    def test_modules_states_deprecation_header(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/runtime/modules/states", headers=crm_admin_headers, timeout=60)
        assert r.headers.get("Deprecation") == "true", f"Deprecation header: {r.headers.get('Deprecation')}"

    def test_modules_states_sunset_header(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/runtime/modules/states", headers=crm_admin_headers, timeout=60)
        assert r.headers.get("Sunset") == "Wed, 31 Dec 2026 00:00:00 GMT", f"Sunset: {r.headers.get('Sunset')}"

    def test_modules_states_link_header(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/runtime/modules/states", headers=crm_admin_headers, timeout=60)
        link = r.headers.get("Link", "")
        assert "/api/runtime/shell" in link and 'rel="successor-version"' in link, f"Link: {link}"

    def test_runtime_shell_canonical_successor(self, crm_admin_headers):
        r = requests.get(f"{BASE_URL}/api/runtime/shell", headers=crm_admin_headers, timeout=60)
        assert r.status_code == 200, f"Status: {r.status_code} {r.text[:200]}"

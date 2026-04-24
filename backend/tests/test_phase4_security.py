"""
Phase 4 Platform Migration + /admin/setup security hardening tests
Covers:
 - POST /api/admin/setup with admin already present (403 uniform)
 - POST /api/admin/setup old query-param style → 422
 - admin_setup_audit row created on each attempt
 - Regression: POST /api/admin/login still works
 - /api/runtime/shell for CRM + DocFlow tenant users
"""
import os
import time
import pytest
import requests
from motor.motor_asyncio import AsyncIOMotorClient
import asyncio

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://docflow-access-1.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME", "crm_database")


@pytest.fixture(scope="module")
def s():
    return requests.Session()


# ---------- /admin/setup security ----------
class TestAdminSetupSecurity:

    def test_setup_returns_403_when_admin_exists_uniform_message(self, s):
        r = s.post(f"{API}/admin/setup", json={
            "email": "attacker@example.com",
            "password": "SomePass123!",
            "first_name": "A",
            "last_name": "B"
        })
        assert r.status_code == 403, f"expected 403, got {r.status_code} body={r.text}"
        body = r.json()
        detail = body.get("detail", "")
        assert detail == "Setup is locked. Contact your platform administrator.", f"non-uniform detail: {detail!r}"
        # must not leak any real admin email
        assert "superadmin@example.com" not in r.text.lower()

    def test_setup_rejects_query_param_style_no_body(self, s):
        # Old style: credentials in query, no JSON body → pydantic should 422
        r = s.post(
            f"{API}/admin/setup?email=attacker@example.com&password=whatever",
            headers={"Content-Type": "application/json"},
        )
        assert r.status_code == 422, f"expected 422 for missing body, got {r.status_code} body={r.text}"

    def test_setup_wrong_setup_token_still_403_gate1_wins(self, s):
        # Gate 1 (admin exists) must short-circuit — wrong token returns same uniform 403
        r = s.post(
            f"{API}/admin/setup",
            json={"email": "x@x.com", "password": "SomePass123!", "first_name": "A", "last_name": "B"},
            headers={"X-Setup-Token": "definitely-wrong-token"},
        )
        assert r.status_code == 403
        assert r.json().get("detail") == "Setup is locked. Contact your platform administrator."

    def test_setup_audit_row_written(self, s):
        """Verify that an admin_setup_audit row is written for each attempt."""
        if not MONGO_URL:
            pytest.skip("MONGO_URL not configured")

        # Marker email to find our row
        marker = f"audittest+{int(time.time())}@example.com"
        r = s.post(f"{API}/admin/setup", json={
            "email": marker,
            "password": "SomePass123!",
            "first_name": "A",
            "last_name": "B",
        })
        assert r.status_code == 403

        async def _find():
            client = AsyncIOMotorClient(MONGO_URL)
            db = client[DB_NAME]
            # allow eventual write
            for _ in range(5):
                doc = await db.admin_setup_audit.find_one(
                    {"email_attempted": marker.lower()}, {"_id": 0}
                )
                if doc:
                    return doc
                await asyncio.sleep(0.4)
            return None

        doc = asyncio.get_event_loop().run_until_complete(_find())
        assert doc is not None, "no admin_setup_audit row was persisted"
        assert doc.get("success") is False
        assert doc.get("reason", "").startswith("denied:"), f"bad reason: {doc.get('reason')}"
        for key in ("timestamp", "email_attempted", "success", "reason", "ip", "user_agent"):
            assert key in doc, f"missing audit field: {key}"


# ---------- /admin/login regression ----------
class TestAdminLoginRegression:
    def test_admin_login_superadmin(self, s):
        r = s.post(f"{API}/admin/login", json={
            "email": "superadmin@example.com",
            "password": "admin123"
        })
        assert r.status_code == 200, f"login failed: {r.status_code} body={r.text}"
        body = r.json()
        assert "access_token" in body and isinstance(body["access_token"], str) and len(body["access_token"]) > 10
        assert body.get("token_type") == "bearer"
        assert body.get("user", {}).get("email", "").lower() == "superadmin@example.com"


# ---------- /runtime/shell (Phase 4) ----------
def _tenant_login(s, email, password):
    # Try common login endpoints
    for ep in ("/auth/login", "/users/login", "/login"):
        r = s.post(f"{API}{ep}", json={"email": email, "password": password})
        if r.status_code == 200:
            b = r.json()
            tok = b.get("access_token") or b.get("token")
            if tok:
                return tok
    return None


class TestRuntimeShell:
    def test_shell_crm_tenant(self, s):
        tok = _tenant_login(s, "testuser@emergent.com", "Test123!")
        if not tok:
            pytest.skip("CRM tenant login unavailable on tested endpoints")
        r = s.get(f"{API}/runtime/shell", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200, f"shell fetch failed {r.status_code}: {r.text[:300]}"
        body = r.json()
        for k in ("effectiveAppAccessList", "launcherItems", "defaultLandingApp", "accessPending", "meta"):
            assert k in body, f"missing shell key: {k}"
        assert isinstance(body["launcherItems"], list)
        assert isinstance(body["effectiveAppAccessList"], list)
        assert "data_source" in body.get("meta", {})

    def test_shell_docflow_tenant(self, s):
        tok = _tenant_login(s, "admin@democorp.com", "DemoPass123!")
        if not tok:
            pytest.skip("DocFlow tenant login unavailable")
        r = s.get(f"{API}/runtime/shell", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200
        body = r.json()
        # DocFlow tenant should have docflow in effective access list or launcher items
        access_ids = {str(x).lower() for x in body.get("effectiveAppAccessList", [])}
        launcher_ids = {
            (item.get("id") or item.get("app_id") or item.get("key") or "").lower()
            for item in body.get("launcherItems", []) if isinstance(item, dict)
        }
        combined = access_ids | launcher_ids
        assert any("docflow" in x or "doc_flow" in x for x in combined), (
            f"docflow not present in shell response for DocFlow tenant: access={access_ids}, launcher={launcher_ids}"
        )

    def test_shell_requires_auth(self, s):
        r = s.get(f"{API}/runtime/shell")
        assert r.status_code in (401, 403), f"expected auth required, got {r.status_code}"

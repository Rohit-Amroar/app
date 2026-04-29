"""
Round 2 / Batch D — Sales Console Page Versions tests.

Covers:
  * Snapshot lifecycle (POST /pages/{page_id}/versions): v1 → v2 increment.
  * GET list excludes heavy fields (snapshot/components/layout) and is sorted
    newest-first.
  * GET single version returns full snapshot incl. components and layout.
  * Restore creates auto-snapshot AND overwrites live page; resp shape valid.
  * DELETE removes version; second DELETE returns 404.
  * 404 on unknown page_id for all 5 endpoints; 404 on unknown version_id
    for GET / restore / DELETE.
  * Tenant isolation: tenant A's snapshot is not visible to tenant B.
"""
from __future__ import annotations

import os
import uuid
import pytest
import requests

try:
    from dotenv import load_dotenv
    load_dotenv("/app/backend/.env")
except Exception:
    pass

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL")
if not BASE_URL:
    try:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    BASE_URL = line.split("=", 1)[1].strip()
                    break
    except Exception:
        pass
BASE_URL = (BASE_URL or "").rstrip("/")
API = f"{BASE_URL}/api"

SUPER_ADMIN = ("testuser@emergent.com", "Test123!")
DEMO_ADMIN = ("admin@democorp.com", "DemoPass123!")
DEMO_EMPLOYEE = ("employee@democorp.com", "Employee123!")

# Known-good super-admin fixture from review request
SALES_APP_ID = "839ede8a-48b3-4edb-afe4-5f31fab4ec4f"
SALES_HOME_PAGE_ID = "9b245714-43b7-4d62-81d0-4ae72e42089b"


def _login(email: str, password: str) -> str:
    last = None
    for _ in range(3):
        try:
            r = requests.post(
                f"{API}/auth/login",
                json={"email": email, "password": password},
                timeout=60,
            )
            if r.status_code == 200:
                return r.json()["access_token"]
            last = (r.status_code, r.text[:120])
        except requests.exceptions.RequestException as exc:
            last = ("exc", str(exc)[:120])
    pytest.skip(f"login failed for {email}: {last}")


def _h(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def super_token() -> str:
    return _login(*SUPER_ADMIN)


@pytest.fixture(scope="module")
def demo_admin_token() -> str:
    return _login(*DEMO_ADMIN)


@pytest.fixture(scope="module")
def demo_emp_token() -> str:
    # may 403 if employee lacks app_manager access — used for negative checks
    try:
        return _login(*DEMO_EMPLOYEE)
    except Exception:
        pytest.skip("demo employee login unavailable")


@pytest.fixture(scope="module")
def page_id(super_token) -> str:
    """Confirm the known Sales Console page exists for super-admin tenant."""
    r = requests.get(
        f"{API}/app-manager/apps/{SALES_APP_ID}/pages",
        headers=_h(super_token),
        timeout=15,
    )
    if r.status_code != 200:
        pytest.skip(f"app pages unavailable: {r.status_code}")
    pages = r.json()
    if isinstance(pages, dict):
        pages = pages.get("pages") or pages.get("items") or []
    ids = [p.get("id") for p in pages if isinstance(p, dict)]
    if SALES_HOME_PAGE_ID in ids:
        return SALES_HOME_PAGE_ID
    if pages:
        return pages[0]["id"]
    pytest.skip("no pages in Sales Console app")


@pytest.fixture(scope="module")
def created_versions(super_token, page_id):
    """Track version ids so module teardown can clean them up."""
    ids: list[str] = []
    yield ids
    for vid in ids:
        try:
            requests.delete(
                f"{API}/app-manager/pages/{page_id}/versions/{vid}",
                headers=_h(super_token),
                timeout=10,
            )
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Snapshot lifecycle
# ---------------------------------------------------------------------------
class TestSnapshotLifecycle:
    def test_create_first_snapshot(self, super_token, page_id, created_versions):
        r = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token),
            json={"comment": "TEST_baseline_v1"},
            timeout=15,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["page_id"] == page_id
        assert data["version_number"] == 1 or data["version_number"] >= 1  # tolerate prior data
        assert data["comment"] == "TEST_baseline_v1"
        assert "snapshot" in data and isinstance(data["snapshot"], dict)
        assert data["snapshot"].get("id") == page_id
        assert "_id" not in data
        assert data.get("created_by_email")
        created_versions.append(data["id"])
        # Stash for following tests
        pytest.first_version_id = data["id"]
        pytest.first_version_number = data["version_number"]

    def test_create_second_snapshot_increments(self, super_token, page_id, created_versions):
        r = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token),
            json={"comment": "TEST_baseline_v2"},
            timeout=15,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["version_number"] == pytest.first_version_number + 1
        created_versions.append(data["id"])
        pytest.second_version_id = data["id"]
        pytest.second_version_number = data["version_number"]

    def test_create_snapshot_empty_comment_ok(self, super_token, page_id, created_versions):
        r = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token),
            json={},
            timeout=15,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["comment"] is None
        created_versions.append(d["id"])


# ---------------------------------------------------------------------------
# List projection
# ---------------------------------------------------------------------------
class TestListProjection:
    def test_list_newest_first_excludes_heavy_fields(self, super_token, page_id):
        r = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token),
            timeout=15,
        )
        assert r.status_code == 200
        rows = r.json()
        assert isinstance(rows, list)
        assert len(rows) >= 2
        # newest-first
        nums = [row["version_number"] for row in rows]
        assert nums == sorted(nums, reverse=True), f"not newest-first: {nums}"
        # heavy fields excluded
        for row in rows:
            assert "snapshot" not in row, "snapshot must be excluded from list"
            assert "components" not in row, "components must be excluded"
            assert "layout" not in row, "layout must be excluded"
            assert "_id" not in row
            assert "id" in row and "version_number" in row


# ---------------------------------------------------------------------------
# Get full version
# ---------------------------------------------------------------------------
class TestGetVersion:
    def test_get_full_snapshot(self, super_token, page_id):
        vid = pytest.first_version_id
        r = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions/{vid}",
            headers=_h(super_token),
            timeout=15,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["id"] == vid
        assert "snapshot" in d
        assert "components" in d
        assert "layout" in d
        assert "_id" not in d


# ---------------------------------------------------------------------------
# Restore (auto-snapshot + overwrite)
# ---------------------------------------------------------------------------
class TestRestore:
    def test_restore_creates_auto_snapshot(self, super_token, page_id, created_versions):
        # Count before
        before = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token), timeout=15,
        ).json()
        n_before = len(before)

        r = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions/{pytest.first_version_id}/restore",
            headers=_h(super_token),
            timeout=20,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "restored"
        assert d["from_version_number"] == pytest.first_version_number
        assert d.get("auto_snapshot_id")
        assert d.get("page", {}).get("id") == page_id
        assert d["page"].get("restored_from_version_id") == pytest.first_version_id
        assert d["page"].get("restored_from_version_number") == pytest.first_version_number

        # The auto snapshot should appear in the list with is_auto=True at the top
        after = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token), timeout=15,
        ).json()
        assert len(after) == n_before + 1
        auto = next((row for row in after if row["id"] == d["auto_snapshot_id"]), None)
        assert auto is not None, "auto-snapshot row missing from list"
        assert auto.get("is_auto") is True
        created_versions.append(d["auto_snapshot_id"])


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------
class TestDelete:
    def test_delete_then_404(self, super_token, page_id, created_versions):
        # Create a throwaway snapshot to delete
        c = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token),
            json={"comment": "TEST_delete_me"},
            timeout=15,
        )
        assert c.status_code == 200
        vid = c.json()["id"]
        created_versions.append(vid)

        r1 = requests.delete(
            f"{API}/app-manager/pages/{page_id}/versions/{vid}",
            headers=_h(super_token), timeout=15,
        )
        assert r1.status_code == 200
        assert r1.json()["status"] == "deleted"

        r2 = requests.delete(
            f"{API}/app-manager/pages/{page_id}/versions/{vid}",
            headers=_h(super_token), timeout=15,
        )
        assert r2.status_code == 404


# ---------------------------------------------------------------------------
# 404 cases
# ---------------------------------------------------------------------------
class TestNotFound:
    UNKNOWN_PAGE = "00000000-0000-0000-0000-000000000000"
    UNKNOWN_VERSION = "11111111-1111-1111-1111-111111111111"

    def test_post_unknown_page(self, super_token):
        r = requests.post(
            f"{API}/app-manager/pages/{self.UNKNOWN_PAGE}/versions",
            headers=_h(super_token), json={}, timeout=15,
        )
        assert r.status_code == 404

    def test_list_unknown_page(self, super_token):
        r = requests.get(
            f"{API}/app-manager/pages/{self.UNKNOWN_PAGE}/versions",
            headers=_h(super_token), timeout=15,
        )
        assert r.status_code == 404

    def test_get_unknown_page(self, super_token):
        r = requests.get(
            f"{API}/app-manager/pages/{self.UNKNOWN_PAGE}/versions/{self.UNKNOWN_VERSION}",
            headers=_h(super_token), timeout=15,
        )
        assert r.status_code == 404

    def test_restore_unknown_page(self, super_token):
        r = requests.post(
            f"{API}/app-manager/pages/{self.UNKNOWN_PAGE}/versions/{self.UNKNOWN_VERSION}/restore",
            headers=_h(super_token), timeout=15,
        )
        assert r.status_code == 404

    def test_delete_unknown_page(self, super_token):
        r = requests.delete(
            f"{API}/app-manager/pages/{self.UNKNOWN_PAGE}/versions/{self.UNKNOWN_VERSION}",
            headers=_h(super_token), timeout=15,
        )
        assert r.status_code == 404

    def test_get_unknown_version_on_real_page(self, super_token, page_id):
        r = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions/{self.UNKNOWN_VERSION}",
            headers=_h(super_token), timeout=15,
        )
        assert r.status_code == 404

    def test_restore_unknown_version_on_real_page(self, super_token, page_id):
        r = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions/{self.UNKNOWN_VERSION}/restore",
            headers=_h(super_token), timeout=15,
        )
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Tenant isolation
# ---------------------------------------------------------------------------
class TestTenantIsolation:
    def test_demo_user_cannot_see_other_tenant_page(self, super_token, page_id, demo_admin_token, created_versions):
        # Super-admin creates a fresh snapshot
        c = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(super_token),
            json={"comment": "TEST_tenant_isolation"},
            timeout=15,
        )
        assert c.status_code == 200
        vid = c.json()["id"]
        created_versions.append(vid)

        # Demo admin tries to LIST snapshots for tenant A's page_id
        r_list = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(demo_admin_token), timeout=15,
        )
        # Either 404 (page-scope tenant guard) or 403 (app gate). Must NOT be 200 with snapshots.
        assert r_list.status_code in (403, 404), f"expected isolation, got {r_list.status_code} {r_list.text[:120]}"

        # Demo admin GET specific version
        r_get = requests.get(
            f"{API}/app-manager/pages/{page_id}/versions/{vid}",
            headers=_h(demo_admin_token), timeout=15,
        )
        assert r_get.status_code in (403, 404)

        # Demo admin POST snapshot on tenant A's page
        r_post = requests.post(
            f"{API}/app-manager/pages/{page_id}/versions",
            headers=_h(demo_admin_token),
            json={"comment": "TEST_should_fail"},
            timeout=15,
        )
        assert r_post.status_code in (403, 404)

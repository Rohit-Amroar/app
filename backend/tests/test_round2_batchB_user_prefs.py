"""
Round 2 / Batch B — User App Preferences (per-user) backend tests.

Coverage:
  * Auth gate (401 without token).
  * GET /api/platform/me/app-preferences scoped to JWT tenant+user.
  * PUT /api/platform/me/app-preferences/default with valid app_code.
  * PUT /api/platform/me/app-preferences/default with null clears default.
  * PUT /api/platform/me/app-preferences/default with bogus app_code → 404.
  * PUT /api/platform/me/app-preferences/{app_code} valid upsert → 200 fields list.
  * PUT /api/platform/me/app-preferences/{app_code} empty body → 400.
  * DELETE /api/platform/me/app-preferences/{app_code} works; second call returns noop.
  * GET /api/runtime/shell layers prefs into launcherItems + defaultLandingApp.
  * Tenant isolation: super-admin tenant A pref does NOT show up for employee tenant B.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, Tuple

import pytest
import requests

BASE_URL = os.environ.get("BACKEND_BASE_URL", "http://localhost:8001").rstrip("/")
LOGIN = f"{BASE_URL}/api/auth/login"
PREFS_LIST = f"{BASE_URL}/api/platform/me/app-preferences"
PREFS_DEFAULT = f"{BASE_URL}/api/platform/me/app-preferences/default"
SHELL = f"{BASE_URL}/api/runtime/shell"

SUPER = ("testuser@emergent.com", "Test123!")
EMPLOYEE = ("employee@democorp.com", "Employee123!")


def _login(email: str, password: str) -> Tuple[str, Dict[str, Any]]:
    r = requests.post(LOGIN, json={"email": email, "password": password}, timeout=60)
    assert r.status_code == 200, f"login failed for {email}: {r.status_code} {r.text}"
    data = r.json()
    token = data.get("access_token") or data.get("token")
    assert token, f"no access_token in login response: {data.keys()}"
    return token, data


def _h(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def super_token() -> str:
    return _login(*SUPER)[0]


@pytest.fixture(scope="module")
def employee_token() -> str:
    return _login(*EMPLOYEE)[0]


@pytest.fixture(scope="module")
def super_login_payload() -> Dict[str, Any]:
    return _login(*SUPER)[1]


# ---------------------------------------------------------------------------
# Auth gate
# ---------------------------------------------------------------------------


class TestAuthGate:
    def test_list_no_token_401(self):
        r = requests.get(PREFS_LIST, timeout=60)
        assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}"

    def test_set_default_no_token_401(self):
        r = requests.put(PREFS_DEFAULT, json={"app_code": "docflow"}, timeout=60)
        assert r.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Default app
# ---------------------------------------------------------------------------


class TestDefaultApp:
    def test_clear_then_set_then_clear_default(self, super_token):
        # Start clean
        r0 = requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": None}, timeout=60)
        assert r0.status_code == 200, r0.text
        assert r0.json().get("status") == "cleared"

        # Set default to docflow
        r1 = requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": "docflow"}, timeout=60)
        assert r1.status_code == 200, r1.text
        body = r1.json()
        assert body.get("status") == "updated"
        assert body.get("app_code") == "docflow"

        # Verify in list
        r2 = requests.get(PREFS_LIST, headers=_h(super_token), timeout=60)
        assert r2.status_code == 200
        rows = r2.json()
        assert isinstance(rows, list)
        defaults = [r for r in rows if r.get("is_default") is True]
        assert len(defaults) == 1, f"expected exactly one default, got {len(defaults)}: {defaults}"
        assert defaults[0]["app_code"] == "docflow"

        # Clear via null
        r3 = requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": None}, timeout=60)
        assert r3.status_code == 200
        assert r3.json().get("status") == "cleared"

        r4 = requests.get(PREFS_LIST, headers=_h(super_token), timeout=60)
        defaults_after = [r for r in r4.json() if r.get("is_default") is True]
        assert defaults_after == [], f"defaults not cleared: {defaults_after}"

    def test_set_default_with_bogus_code_404(self, super_token):
        r = requests.put(
            PREFS_DEFAULT,
            headers=_h(super_token),
            json={"app_code": "this_app_does_not_exist_xyz"},
            timeout=60,
        )
        assert r.status_code == 404, f"expected 404, got {r.status_code}: {r.text}"
        body = r.json()
        # detail field expected
        assert "App not found" in (body.get("detail") or "")

    def test_set_default_replaces_previous(self, super_token):
        # set docflow
        requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": "docflow"}, timeout=60)
        # set sales_console
        r = requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": "sales_console"}, timeout=60)
        assert r.status_code == 200, r.text

        rows = requests.get(PREFS_LIST, headers=_h(super_token), timeout=60).json()
        defaults = [r for r in rows if r.get("is_default") is True]
        assert len(defaults) == 1
        assert defaults[0]["app_code"] == "sales_console"

        # cleanup
        requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": None}, timeout=60)


# ---------------------------------------------------------------------------
# Per-app upsert
# ---------------------------------------------------------------------------


class TestPerAppPrefUpsert:
    APP = "docflow"

    def test_upsert_valid_fields(self, super_token):
        body = {
            "label_override": "My DocFlow",
            "icon_override": "rocket",
            "is_pinned": True,
            "sort_order": 5,
        }
        r = requests.put(f"{PREFS_LIST}/{self.APP}", headers=_h(super_token), json=body, timeout=60)
        assert r.status_code == 200, r.text
        out = r.json()
        assert out.get("status") == "updated"
        assert out.get("app_code") == self.APP
        assert set(["label_override", "icon_override", "is_pinned", "sort_order"]).issubset(set(out.get("fields", [])))

        # verify persistence
        rows = requests.get(PREFS_LIST, headers=_h(super_token), timeout=60).json()
        match = [r for r in rows if r.get("app_code") == self.APP]
        assert match and match[0].get("label_override") == "My DocFlow"
        assert match[0].get("icon_override") == "rocket"
        assert match[0].get("is_pinned") is True
        assert match[0].get("sort_order") == 5

    def test_upsert_empty_body_400(self, super_token):
        r = requests.put(f"{PREFS_LIST}/{self.APP}", headers=_h(super_token), json={}, timeout=60)
        assert r.status_code == 400, f"expected 400, got {r.status_code}: {r.text}"
        assert "No valid fields supplied" in (r.json().get("detail") or "")

    def test_upsert_unknown_app_404(self, super_token):
        r = requests.put(
            f"{PREFS_LIST}/this_does_not_exist_app",
            headers=_h(super_token),
            json={"is_pinned": True},
            timeout=60,
        )
        assert r.status_code == 404

    def test_delete_then_noop(self, super_token):
        # ensure something exists first
        requests.put(
            f"{PREFS_LIST}/{self.APP}",
            headers=_h(super_token),
            json={"is_pinned": True},
            timeout=60,
        )
        r1 = requests.delete(f"{PREFS_LIST}/{self.APP}", headers=_h(super_token), timeout=60)
        assert r1.status_code == 200
        assert r1.json().get("status") == "reset"

        r2 = requests.delete(f"{PREFS_LIST}/{self.APP}", headers=_h(super_token), timeout=60)
        assert r2.status_code == 200
        assert r2.json().get("status") == "noop"


# ---------------------------------------------------------------------------
# Shell integration
# ---------------------------------------------------------------------------


class TestShellIntegration:
    def test_shell_layers_prefs(self, super_token):
        # Set a known pref and a default
        requests.put(
            f"{PREFS_LIST}/docflow",
            headers=_h(super_token),
            json={"label_override": "My DocFlow", "icon_override": "rocket", "is_pinned": True},
            timeout=60,
        )
        requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": "docflow"}, timeout=60)

        time.sleep(0.5)

        r = requests.get(SHELL, headers=_h(super_token), timeout=60)
        assert r.status_code == 200, r.text
        shell = r.json()

        launcher = shell.get("launcherItems") or shell.get("launcher_items") or []
        assert isinstance(launcher, list) and launcher, f"launcherItems missing/empty: keys={list(shell.keys())}"

        docflow_item = next((it for it in launcher if (it.get("app_code") or it.get("appCode")) == "docflow"), None)
        assert docflow_item is not None, f"docflow not in launcher: {[it.get('app_code') or it.get('appCode') for it in launcher]}"
        # label override layered
        label = docflow_item.get("label") or docflow_item.get("label_override") or docflow_item.get("name")
        assert label == "My DocFlow", f"expected label override 'My DocFlow', got {label!r}"
        # icon override layered
        icon = docflow_item.get("icon") or docflow_item.get("icon_override")
        assert icon == "rocket", f"expected icon override 'rocket', got {icon!r}"
        # pinned layered
        assert docflow_item.get("is_pinned") is True or docflow_item.get("isPinned") is True

        default_app = shell.get("defaultLandingApp") or shell.get("default_landing_app") or shell.get("default_app_code")
        assert default_app in ("docflow", "/docflow") or (isinstance(default_app, dict) and default_app.get("app_code") == "docflow"), \
            f"defaultLandingApp not reflecting override: {default_app}"

        # effective permissions present (under permissionSummary in this shell)
        perms = (
            shell.get("permissionSummary")
            or shell.get("permission_summary")
            or shell.get("effectivePermissions")
            or shell.get("effective_permissions")
            or shell.get("permissions")
        )
        assert perms is not None, f"permission summary missing from shell: keys={list(shell.keys())}"

        # cleanup
        requests.delete(f"{PREFS_LIST}/docflow", headers=_h(super_token), timeout=60)
        requests.put(PREFS_DEFAULT, headers=_h(super_token), json={"app_code": None}, timeout=60)


# ---------------------------------------------------------------------------
# Tenant isolation
# ---------------------------------------------------------------------------


class TestTenantIsolation:
    def test_super_pref_invisible_to_other_tenant_user(self, super_token, employee_token):
        # Super sets an unmistakable label override
        marker = f"SUPERSECRET_{int(time.time())}"
        r = requests.put(
            f"{PREFS_LIST}/docflow",
            headers=_h(super_token),
            json={"label_override": marker, "is_pinned": True},
            timeout=60,
        )
        assert r.status_code == 200

        # Employee in tenant B should NOT see it
        r2 = requests.get(PREFS_LIST, headers=_h(employee_token), timeout=60)
        assert r2.status_code == 200
        emp_rows = r2.json()
        for row in emp_rows:
            assert row.get("label_override") != marker, f"tenant isolation breach: employee saw super-admin pref {row}"

        # cleanup super's pref
        requests.delete(f"{PREFS_LIST}/docflow", headers=_h(super_token), timeout=60)

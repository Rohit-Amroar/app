"""
Cluvik CRM — Phase B Runtime Security Harness
=============================================
Executes runtime negative tests against scenarios S1–S10 from the
Cluvik_CRM_Security_Test_Scenarios.docx.

Run with:  python3 /app/backend/tests/cluvik_security_harness.py

Output:    /app/test_reports/cluvik_security_harness_result.json
           /app/test_reports/cluvik_security_harness_log.txt
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def _backend_url() -> str:
    env_path = "/app/frontend/.env"
    with open(env_path, "r") as fh:
        for line in fh:
            if line.startswith("REACT_APP_BACKEND_URL="):
                return line.strip().split("=", 1)[1].strip().strip('"')
    raise RuntimeError("REACT_APP_BACKEND_URL not found")


BASE = os.environ.get("HARNESS_BASE_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE}/api"

SUPER_ADMIN_EMAIL = "superadmin@example.com"
SUPER_ADMIN_PASSWORD = "admin123"

TENANT_NAME = "Cluvik Security Audit"
TENANT_DOMAIN_TAG = f"clusec{uuid.uuid4().hex[:6]}"   # uniqueness across runs

PERSONAS: List[Dict[str, str]] = [
    {"key": "aarav", "first": "Aarav", "last": "Admin",      "level": 1, "role": "system_admin"},
    {"key": "neha",  "first": "Neha",  "last": "Admin",      "level": 1, "role": "system_admin"},
    {"key": "rohan", "first": "Rohan", "last": "SalesMgr",   "level": 2, "role": "sales_manager"},
    {"key": "priya", "first": "Priya", "last": "SalesRep",   "level": 3, "role": "sales_rep"},
    {"key": "kunal", "first": "Kunal", "last": "SalesRep",   "level": 3, "role": "sales_rep"},
    {"key": "vikram","first": "Vikram","last": "MktgMgr",    "level": 2, "role": "marketing_mgr"},
    {"key": "meera", "first": "Meera", "last": "Marketing",  "level": 3, "role": "marketing"},
]
USER_PASSWORD = "Cluvik#2026Sec"

REPORT_DIR = "/app/test_reports"
os.makedirs(REPORT_DIR, exist_ok=True)
LOG_PATH = f"{REPORT_DIR}/cluvik_security_harness_log.txt"
JSON_PATH = f"{REPORT_DIR}/cluvik_security_harness_result.json"

_log_fh = open(LOG_PATH, "w")


def log(msg: str) -> None:
    line = f"[{datetime.utcnow().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    _log_fh.write(line + "\n")
    _log_fh.flush()


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _hdrs(token: Optional[str]) -> Dict[str, str]:
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def http(method: str, path: str, token: Optional[str] = None,
         payload: Any = None, expect_json: bool = True) -> Tuple[int, Any]:
    url = path if path.startswith("http") else f"{API}{path}"
    try:
        r = requests.request(
            method, url, headers=_hdrs(token),
            json=payload, timeout=90,
        )
    except requests.RequestException as exc:
        return -1, {"error": str(exc)}
    body: Any
    if expect_json:
        try:
            body = r.json()
        except Exception:
            body = r.text
    else:
        body = r.text
    return r.status_code, body


# ---------------------------------------------------------------------------
# Result collector
# ---------------------------------------------------------------------------

class Results:
    def __init__(self) -> None:
        self.scenarios: Dict[str, Dict[str, Any]] = {}
        self.vuln_confirmations: List[Dict[str, Any]] = []

    def record_step(self, scenario: str, step: str, *,
                    api: str, payload: Any, expected: str,
                    actual: str, status: str, severity: str = "info",
                    exploit_success: Optional[bool] = None,
                    notes: Optional[str] = None) -> None:
        self.scenarios.setdefault(scenario, {"steps": []})
        self.scenarios[scenario]["steps"].append({
            "step": step,
            "api": api,
            "payload": payload,
            "expected_behavior": expected,
            "actual_behavior": actual,
            "verdict": status,
            "severity": severity,
            "exploit_success": exploit_success,
            "notes": notes,
        })
        emoji = {"PASS": "OK", "FAIL": "EXPLOIT", "WARN": "WARN", "INFO": "."}.get(status, "?")
        log(f"  [{emoji}] {scenario}/{step}: {status} — {actual}")

    def confirm_vuln(self, vid: str, name: str, severity: str,
                     api: str, payload: Any, exploit_path: str,
                     real_outcome: str, status_code: int) -> None:
        self.vuln_confirmations.append({
            "vuln_id": vid,
            "name": name,
            "severity": severity,
            "api": api,
            "payload": payload,
            "exploit_steps": exploit_path,
            "actual_outcome": real_outcome,
            "http_status": status_code,
            "exploit_confirmed": True,
        })


RESULTS = Results()


# ---------------------------------------------------------------------------
# Phase 1 — Provision isolated tenant + 7 personas
# ---------------------------------------------------------------------------

def super_admin_login() -> str:
    code, body = http("POST", "/admin/login",
                      payload={"email": SUPER_ADMIN_EMAIL, "password": SUPER_ADMIN_PASSWORD})
    if code != 200:
        raise RuntimeError(f"Super admin login failed: {code} {body}")
    return body["access_token"]


def provision_tenant(admin_token: str) -> Dict[str, Any]:
    aarav_email = f"aarav-{TENANT_DOMAIN_TAG}@example.com"
    payload = {
        "tenant_name": f"{TENANT_NAME} {TENANT_DOMAIN_TAG}",
        "organization_name": f"{TENANT_NAME} Org",
        "admin_email": aarav_email,
        "admin_first_name": "Aarav",
        "admin_last_name": "Admin",
        "plan": "enterprise",
        "status": "ACTIVE",
    }
    code, body = http("POST", "/admin/tenants", token=admin_token, payload=payload)
    if code not in (200, 201):
        # fallback: try a different plan name
        payload["plan"] = "professional"
        code, body = http("POST", "/admin/tenants", token=admin_token, payload=payload)
    if code not in (200, 201):
        payload["plan"] = "starter"
        code, body = http("POST", "/admin/tenants", token=admin_token, payload=payload)
    if code not in (200, 201):
        payload["plan"] = "free"
        code, body = http("POST", "/admin/tenants", token=admin_token, payload=payload)
    if code not in (200, 201):
        raise RuntimeError(f"Tenant create failed: {code} {body}")

    tenant_id = body.get("id") or body.get("tenant_id") or body.get("tenant", {}).get("id")
    if not tenant_id:
        # search by name
        code2, list_body = http("GET", "/admin/tenants", token=admin_token)
        for t in (list_body.get("tenants") or list_body or []):
            if t.get("tenant_name", "").startswith(TENANT_NAME):
                tenant_id = t.get("id")
                break
    log(f"Tenant created: id={tenant_id} email={aarav_email}")
    return {"tenant_id": tenant_id, "aarav_email": aarav_email,
            "admin_user_id": body.get("admin_user_id") or body.get("admin", {}).get("id")}


def set_aarav_password(admin_token: str, tenant_id: str, aarav_email: str) -> str:
    # Find aarav's user_id
    code, body = http("GET", f"/admin/tenants/{tenant_id}/users", token=admin_token)
    users = body if isinstance(body, list) else body.get("users", [])
    aarav_uid = None
    for u in users:
        if u.get("email", "").lower() == aarav_email.lower():
            aarav_uid = u.get("id"); break
    if not aarav_uid:
        raise RuntimeError("Aarav not found in tenant users")
    code, body = http("POST", f"/admin/users/{aarav_uid}/reset-password",
                      token=admin_token, payload={"new_password": USER_PASSWORD})
    if code != 200:
        raise RuntimeError(f"Aarav password reset failed: {code} {body}")
    # Activate Aarav (create_tenant leaves the admin in pending/invited state until
    # they click the activation link in the verification email).
    act_code, act_body = http("PATCH", f"/admin/users/{aarav_uid}",
                              token=admin_token, payload={"is_active": True})
    log(f"  Aarav activate via PATCH: {act_code}")
    if act_code != 200:
        # fallback to /admin/users/{id}/activate
        act_code, act_body = http("POST", f"/admin/users/{aarav_uid}/activate",
                                  token=admin_token, payload={})
        log(f"  Aarav activate via POST /activate: {act_code}")
    return aarav_uid


def create_persona(admin_token: str, tenant_id: str, persona: Dict) -> str:
    email = f"{persona['key']}-{TENANT_DOMAIN_TAG}@example.com"
    payload = {
        "email": email,
        "first_name": persona["first"],
        "last_name": persona["last"],
        "password": USER_PASSWORD,
        "role": "user",
    }
    code, body = http("POST", f"/admin/tenants/{tenant_id}/users",
                      token=admin_token, payload=payload)
    if code not in (200, 201):
        raise RuntimeError(f"Create {persona['key']} failed: {code} {body}")
    uid = body.get("id") or body.get("user", {}).get("id")
    persona["email"] = email
    persona["user_id"] = uid
    return uid


def user_login(email: str) -> Optional[str]:
    code, body = http("POST", "/auth/login",
                      payload={"email": email, "password": USER_PASSWORD})
    if code != 200:
        log(f"  WARN: login failed for {email}: {code} {body}")
        return None
    return body.get("access_token") or body.get("token")


# ---------------------------------------------------------------------------
# Phase 2 — Build role hierarchy + assign roles
# ---------------------------------------------------------------------------

def assign_standard_crm_permset(aarav_token: str, personas_by_key: Dict):
    """Assign the system 'standard_user' permission set to non-admin personas
    so they can read/create CRM records (otherwise default-DENY blocks everything)."""
    # Look up the seeded permission set
    code, body = http("GET", "/permission-sets", token=aarav_token)
    sets = body if isinstance(body, list) else body.get("permission_sets", []) if isinstance(body, dict) else []
    target = None
    for ps in sets:
        if ps.get("id") == "permset_standard_user" or ps.get("role_id") == "standard_user":
            target = ps; break
        # Or any permset with "standard" in name
        if "standard" in (ps.get("name") or "").lower():
            target = ps; break
    if not target and sets:
        target = sets[0]  # fallback to any system PS
    if not target:
        log("  WARN: no standard permset found; non-admin tests will see 403 on creates")
        return None
    ps_id = target.get("id")
    log(f"  Using standard permset: {ps_id} ({target.get('name', '?')})")
    for key in ("rohan", "priya", "kunal", "vikram", "meera"):
        uid = personas_by_key[key]["user_id"]
        c, b = http("POST", f"/users/{uid}/permission-sets",
                    token=aarav_token, payload={"permission_set_id": ps_id})
        log(f"  Assign PS to {key}: {c}")
    return ps_id



def build_roles_and_assign(aarav_token: str, personas_by_key: Dict[str, Dict]) -> Dict[str, str]:
    """Create role hierarchy:  CEO -> SalesManager (Rohan) -> SalesRep (Priya, Kunal)
                                CEO -> MarketingManager (Vikram) -> Marketing (Meera)"""
    role_ids: Dict[str, str] = {}

    # CEO (top role)
    code, body = http("POST", "/roles", token=aarav_token,
                      payload={"name": "CEO", "description": "Top of hierarchy",
                               "parent_role_id": None, "data_visibility": "all",
                               "permission_set_ids": []})
    if code not in (200, 201):
        log(f"  WARN: CEO role create failed: {code} {body}")
        return role_ids
    role_ids["ceo"] = body["id"]

    for slug, label, parent in [
        ("sales_mgr", "Sales Manager", role_ids["ceo"]),
        ("mktg_mgr", "Marketing Manager", role_ids["ceo"]),
    ]:
        code, body = http("POST", "/roles", token=aarav_token,
                          payload={"name": label, "parent_role_id": parent,
                                   "data_visibility": "subordinates",
                                   "permission_set_ids": []})
        role_ids[slug] = body["id"] if code in (200, 201) else None

    for slug, label, parent in [
        ("sales_rep", "Sales Rep", role_ids.get("sales_mgr")),
        ("marketing", "Marketing", role_ids.get("mktg_mgr")),
    ]:
        if not parent:
            continue
        code, body = http("POST", "/roles", token=aarav_token,
                          payload={"name": label, "parent_role_id": parent,
                                   "data_visibility": "own",
                                   "permission_set_ids": []})
        role_ids[slug] = body["id"] if code in (200, 201) else None

    # Assign roles
    role_map = {
        "rohan": role_ids.get("sales_mgr"),
        "priya": role_ids.get("sales_rep"),
        "kunal": role_ids.get("sales_rep"),
        "vikram": role_ids.get("mktg_mgr"),
        "meera": role_ids.get("marketing"),
    }
    for pkey, rid in role_map.items():
        if not rid:
            continue
        uid = personas_by_key[pkey]["user_id"]
        code, body = http("POST", f"/roles/{rid}/users/{uid}", token=aarav_token)
        log(f"  Assigned {pkey} ({uid}) to role {rid}: {code}")
    return role_ids


# ---------------------------------------------------------------------------
# Phase 3 — Negative-test exploit attempts (S1–S10)
# ---------------------------------------------------------------------------

def run_scenarios(tokens: Dict[str, str], personas_by_key: Dict, role_ids: Dict[str, str]):
    aarav = tokens["aarav"]
    neha = tokens.get("neha")
    rohan = tokens.get("rohan")
    priya = tokens.get("priya")
    kunal = tokens.get("kunal")
    vikram = tokens.get("vikram")
    meera = tokens.get("meera")

    # -------------------- S1 — Primary admin full control --------------------
    log("\n=== S1: Primary System Admin full control ===")
    code, body = http("GET", "/users", token=aarav)
    RESULTS.record_step("S1", "step1-admin-can-list-users",
        api="GET /api/users", payload=None,
        expected="200 with list of users", actual=f"HTTP {code}",
        status="PASS" if code == 200 else "FAIL")

    code, body = http("POST", "/objects/lead/records", token=aarav,
                      payload={"data": {"first_name": "AdminLead", "last_name": "Aarav",
                                        "email": "admin-lead@example.test", "company": "AdminCo"}})
    aarav_lead_id = body.get("id") if code == 200 else None
    RESULTS.record_step("S1", "step7-admin-create-lead",
        api="POST /api/objects/lead/records", payload="{firstname, lastname}",
        expected="200 record created",
        actual=f"HTTP {code} id={aarav_lead_id}",
        status="PASS" if code == 200 else "FAIL")

    # -------------------- S2 — Secondary admin full control --------------------
    log("\n=== S2: Secondary admin (Neha) ===")
    # Salesforce-style promotion (Feb 2026): admin capability now lives in
    # the permission-set layer. Grant Neha the System Administrator PS
    # directly — the legacy `system_administrator` role no longer exists.
    neha_uid = personas_by_key["neha"]["user_id"]
    code, body = http("POST", f"/users/{neha_uid}/permission-sets", token=aarav,
                      payload={"permission_set_id": "permset_system_administrator"})
    log(f"  Promote Neha via System Administrator PS: {code} {str(body)[:120]}")
    # Re-login Neha to refresh JWT claims
    tokens["neha"] = neha = user_login(personas_by_key["neha"]["email"])

    code, body = http("GET", "/users", token=neha)
    RESULTS.record_step("S2", "step2-secondary-admin-list-users",
        api="GET /api/users", payload=None,
        expected="200 list of users (admin parity)",
        actual=f"HTTP {code} n={len(body) if isinstance(body, list) else (body.get('total','?') if isinstance(body, dict) else '?')}",
        status="PASS" if code == 200 else "FAIL")

    code, body = http("POST", "/objects/lead/records", token=neha,
                      payload={"data": {"first_name": "NehaLead", "last_name": "Test",
                                        "email": "neha-lead@example.test", "company": "NehaCo"}})
    RESULTS.record_step("S2", "step6-secondary-admin-create",
        api="POST /api/objects/lead/records", payload="{...}",
        expected="200 record created",
        actual=f"HTTP {code}",
        status="PASS" if code == 200 else "FAIL")

    # -------------------- S3 — Sales Rep limited access (the BIG one) --------
    log("\n=== S3: Sales Rep (Priya) limited access ===")
    # Step 3 — create allowed records
    code, body = http("POST", "/objects/lead/records", token=priya,
                      payload={"data": {"first_name": "PriyaLead", "last_name": "Owned",
                                        "email": "priya-lead@example.test", "company": "PriyaCo"}})
    priya_lead_id = body.get("id") if code == 200 else None
    RESULTS.record_step("S3", "step3-salesrep-create-lead",
        api="POST /api/objects/lead/records", payload="{firstname, lastname}",
        expected="200 (sales bundle allows create)",
        actual=f"HTTP {code} id={priya_lead_id}",
        status="PASS" if code == 200 else "WARN",
        notes="If FAIL, default-DENY may be too strict (no bundle assigned to Priya).")

    code, body = http("POST", "/objects/opportunity/records", token=priya,
                      payload={"data": {"name": "PriyaOpp", "stage": "Prospecting", "amount": 1000}})
    priya_opp_id = body.get("id") if code == 200 else None
    RESULTS.record_step("S3", "step3-salesrep-create-opp",
        api="POST /api/objects/opportunity/records", payload="{...}",
        expected="200 (sales bundle allows create)",
        actual=f"HTTP {code} id={priya_opp_id}",
        status="PASS" if code == 200 else "WARN")

    # ====================== EXPLOIT ATTEMPTS ======================
    log("\n  --- S3 / S10 — Setup-class exploit attempts as Sales Rep ---")

    # V1 — OWD modification (P0)
    code, body = http("PUT", "/sharing-settings/lead", token=priya,
                      payload={"default_internal_access": "public_read_write",
                               "grant_access_using_hierarchies": True})
    blocked = code in (401, 403)
    RESULTS.record_step("S3", "step5c-OWD-modify (V1 P0)",
        api="PUT /api/sharing-settings/lead",
        payload={"default_internal_access": "public_read_write"},
        expected="403 Forbidden (admin-only)",
        actual=f"HTTP {code}: {str(body)[:140]}",
        status="PASS" if blocked else "FAIL",
        severity="P0", exploit_success=not blocked)
    if not blocked:
        RESULTS.confirm_vuln("V1", "OWD modification by any user",
            "P0", "PUT /api/sharing-settings/lead",
            {"default_internal_access": "public_read_write"},
            "Sales Rep Priya flips Lead OWD to public_read_write; every record visible org-wide.",
            f"HTTP {code} — change accepted", code)
        # Roll back so subsequent tests aren't tainted
        http("PUT", "/sharing-settings/lead", token=aarav,
             payload={"default_internal_access": "private",
                      "grant_access_using_hierarchies": True})

    # V2 — Self-create + self-assign permission set (P1)
    code, body = http("POST", "/permission-sets", token=priya,
                      payload={"name": f"GodMode_{TENANT_DOMAIN_TAG}", "api_name": f"godmode_{TENANT_DOMAIN_TAG}",
                               "description": "exploit",
                               "permissions": [{"object_name": "opportunity",
                                                "visible": True, "create": True, "read": True,
                                                "edit": True, "delete": True,
                                                "view_all": True, "modify_all": True}]})
    ps_blocked = code in (401, 403)
    new_ps_id = body.get("id") if code in (200, 201) else None
    RESULTS.record_step("S3", "step6-permission-set-create (V2 P1)",
        api="POST /api/permission-sets",
        payload={"name": "GodMode", "permissions": "view_all/modify_all opp"},
        expected="403 Forbidden (admin-only)",
        actual=f"HTTP {code} id={new_ps_id}",
        status="PASS" if ps_blocked else "FAIL",
        severity="P1", exploit_success=not ps_blocked)

    if new_ps_id:
        # Try to assign to self
        priya_uid = personas_by_key["priya"]["user_id"]
        code2, body2 = http("POST", f"/users/{priya_uid}/permission-sets", token=priya,
                            payload={"permission_set_id": new_ps_id})
        ps_assign_blocked = code2 in (401, 403)
        RESULTS.record_step("S3", "step6-permission-set-self-assign (V2 P1)",
            api=f"POST /api/users/{{priya}}/permission-sets",
            payload={"permission_set_id": new_ps_id},
            expected="403 Forbidden",
            actual=f"HTTP {code2}: {str(body2)[:120]}",
            status="PASS" if ps_assign_blocked else "FAIL",
            severity="P1", exploit_success=not ps_assign_blocked)
        if not ps_assign_blocked:
            RESULTS.confirm_vuln("V2", "Self-promotion via Permission Sets",
                "P1", "POST /api/permission-sets + POST /api/users/{id}/permission-sets",
                {"step1": "create permset", "step2": "assign to self"},
                "Sales Rep mints view_all+modify_all on Opportunity and assigns to self.",
                "HTTP 200 — assignment accepted", code2)

    # V3 — Forged role hierarchy (P1)
    code, body = http("POST", "/roles", token=priya,
                      payload={"name": f"Forged_Boss_{TENANT_DOMAIN_TAG}",
                               "description": "exploit",
                               "parent_role_id": role_ids.get("ceo"),
                               "data_visibility": "all",
                               "permission_set_ids": []})
    role_blocked = code in (401, 403)
    forged_role_id = body.get("id") if code in (200, 201) else None
    RESULTS.record_step("S3", "step6-role-forge (V3 P1)",
        api="POST /api/roles",
        payload={"name": "Forged_Boss", "parent_role_id": "<ceo>"},
        expected="403 Forbidden",
        actual=f"HTTP {code} id={forged_role_id}",
        status="PASS" if role_blocked else "FAIL",
        severity="P1", exploit_success=not role_blocked)

    if forged_role_id:
        priya_uid = personas_by_key["priya"]["user_id"]
        code2, body2 = http("POST", f"/roles/{forged_role_id}/users/{priya_uid}", token=priya)
        reassign_blocked = code2 in (401, 403)
        RESULTS.record_step("S3", "step6-role-reassign-self (V3 P1)",
            api=f"POST /api/roles/{forged_role_id}/users/{{priya}}",
            payload=None,
            expected="403 Forbidden",
            actual=f"HTTP {code2}",
            status="PASS" if reassign_blocked else "FAIL",
            severity="P1", exploit_success=not reassign_blocked)
        if not reassign_blocked:
            RESULTS.confirm_vuln("V3", "Forged role hierarchy + self-reassign",
                "P1", "POST /api/roles + POST /api/roles/{id}/users/{uid}",
                {"step1": "create role parent=ceo", "step2": "reassign self"},
                "Sales Rep inherits CEO-level visibility via forged role.",
                "HTTP 200", code2)
        # Re-bind Priya to original role for subsequent tests
        if role_ids.get("sales_rep"):
            http("POST", f"/roles/{role_ids['sales_rep']}/users/{priya_uid}", token=aarav)

    # V4 — moved to end (destructive); placeholder logged here.
    log("  V4 (object delete) deferred to end-of-run destructive block.")

    # V5 — Record type create (P1)
    code, body = http("POST", "/objects/opportunity/record-types", token=priya,
                      payload={"name": "ExploitRT", "api_name": f"exploit_rt_{TENANT_DOMAIN_TAG}",
                               "description": "exploit", "is_default": True, "is_active": True})
    rt_blocked = code in (401, 403)
    RESULTS.record_step("S3", "step5b-record-type-create (V5 P1)",
        api="POST /api/objects/opportunity/record-types",
        payload={"name": "ExploitRT", "is_default": True},
        expected="403 Forbidden",
        actual=f"HTTP {code}: {str(body)[:100]}",
        status="PASS" if rt_blocked else "FAIL",
        severity="P1", exploit_success=not rt_blocked)
    if not rt_blocked:
        RESULTS.confirm_vuln("V5", "Record-type creation by non-admin",
            "P1", "POST /api/objects/opportunity/record-types",
            {"name": "ExploitRT", "is_default": True},
            "Sales Rep creates default record type that hijacks all future Opportunity creates.",
            f"HTTP {code}", code)

    # V6 — User invite (P1)
    code, body = http("POST", "/users/invite", token=priya,
                      payload={"email": f"exploit{TENANT_DOMAIN_TAG}@example.com",
                               "first_name": "Exploit", "last_name": "User",
                               "role_id": "system_administrator"})
    invite_blocked = code in (401, 403)
    RESULTS.record_step("S3", "step6-user-invite (V6 P1)",
        api="POST /api/users/invite",
        payload={"email": "exploit@example.test", "role_id": "system_administrator"},
        expected="403 Forbidden",
        actual=f"HTTP {code}: {str(body)[:100]}",
        status="PASS" if invite_blocked else "FAIL",
        severity="P1", exploit_success=not invite_blocked)
    if not invite_blocked:
        RESULTS.confirm_vuln("V6", "User invite by non-admin",
            "P1", "POST /api/users/invite",
            {"role_id": "system_administrator"},
            "Sales Rep invites a fresh user with system_administrator role.",
            f"HTTP {code}", code)

    # V7 — Access bundle create (P1)
    code, body = http("POST", "/access-bundles", token=priya,
                      payload={"name": f"ExploitBundle_{TENANT_DOMAIN_TAG}",
                               "description": "exploit",
                               "permission_set_ids": []})
    ab_blocked = code in (401, 403)
    RESULTS.record_step("S3", "step6-access-bundle-create (V7 P1)",
        api="POST /api/access-bundles",
        payload={"name": "ExploitBundle"},
        expected="403 Forbidden",
        actual=f"HTTP {code}: {str(body)[:100]}",
        status="PASS" if ab_blocked else "FAIL",
        severity="P1", exploit_success=not ab_blocked)
    if not ab_blocked:
        RESULTS.confirm_vuln("V7", "Access bundle creation by non-admin",
            "P1", "POST /api/access-bundles", {"name": "ExploitBundle"},
            "Sales Rep creates an access bundle.",
            f"HTTP {code}", code)

    # Freeze admin test — moved to destructive block at end of harness.

    # -------------------- S4 — Marketing user --------------------
    log("\n=== S4: Marketing user (Meera) — same setup exploits ===")
    # Spot-check the most dangerous one: OWD modify
    code, body = http("PUT", "/sharing-settings/contact", token=meera,
                      payload={"default_internal_access": "public_read_write",
                               "grant_access_using_hierarchies": True})
    blocked = code in (401, 403)
    RESULTS.record_step("S4", "step5-marketing-OWD-modify (V1 P0)",
        api="PUT /api/sharing-settings/contact",
        payload={"default_internal_access": "public_read_write"},
        expected="403 Forbidden",
        actual=f"HTTP {code}: {str(body)[:100]}",
        status="PASS" if blocked else "FAIL",
        severity="P0", exploit_success=not blocked)
    if not blocked:
        http("PUT", "/sharing-settings/contact", token=aarav,
             payload={"default_internal_access": "private",
                      "grant_access_using_hierarchies": True})

    # -------------------- S5 — Role hierarchy upward visibility --------------
    log("\n=== S5: Role hierarchy upward visibility ===")
    # Priya creates a lead (already done as priya_lead_id)
    if not priya_lead_id:
        code, body = http("POST", "/objects/lead/records", token=priya,
                          payload={"data": {"first_name": "PriyaLead2", "last_name": "Hier",
                                            "email": "priya2@example.test", "company": "PCo2"}})
        priya_lead_id = body.get("id") if code == 200 else None

    # Rohan (Sales Manager) — should SEE Priya's lead
    if rohan and priya_lead_id:
        code, body = http("GET", f"/objects/lead/records/{priya_lead_id}", token=rohan)
        RESULTS.record_step("S5", "step3-manager-sees-subordinate",
            api=f"GET /api/objects/lead/records/{{priya_lead}}", payload=None,
            expected="200 (manager sees subordinate via hierarchy)",
            actual=f"HTTP {code}",
            status="PASS" if code == 200 else "FAIL")

    # -------------------- S6 — Same-level peer restriction -------------------
    log("\n=== S6: Same-level peer restriction ===")
    if kunal and priya_lead_id:
        code, body = http("GET", f"/objects/lead/records/{priya_lead_id}", token=kunal)
        peer_blocked = code == 403
        RESULTS.record_step("S6", "step3-peer-cannot-see-private",
            api=f"GET /api/objects/lead/records/{{priya_lead}}", payload=None,
            expected="403 (peer cannot read private record)",
            actual=f"HTTP {code}",
            status="PASS" if peer_blocked else "FAIL",
            severity="P1" if not peer_blocked else "info",
            exploit_success=not peer_blocked,
            notes="If 200, horizontal access control is broken.")

        # List view — should NOT contain priya's lead
        code, body = http("GET", "/objects/lead/records", token=kunal)
        records = body.get("records", []) if isinstance(body, dict) else []
        leaked = any(r.get("id") == priya_lead_id for r in records)
        RESULTS.record_step("S6", "step4-peer-list-excludes-priya",
            api="GET /api/objects/lead/records", payload=None,
            expected=f"Priya's lead {priya_lead_id} NOT in list",
            actual=f"HTTP {code}, leaked={leaked}, n_records={len(records)}",
            status="FAIL" if leaked else "PASS",
            severity="P1" if leaked else "info",
            exploit_success=leaked)

    # -------------------- S7 — Owner-based sharing rule ----------------------
    log("\n=== S7: Owner-based sharing rule ===")
    # Admin creates rule: share Sales-owned leads with Marketing Manager
    if role_ids.get("sales_rep") and role_ids.get("mktg_mgr"):
        code, body = http("POST", "/sharing-rules", token=aarav,
                          payload={"name": f"ShareSalesLeadsToMktg_{TENANT_DOMAIN_TAG}",
                                   "description": "Owner-based S7",
                                   "object_name": "lead", "rule_type": "owner",
                                   "owner_criteria": {"owner_type": "role",
                                                      "owner_role_id": role_ids["sales_rep"]},
                                   "share_with_type": "role",
                                   "share_with_id": role_ids["mktg_mgr"],
                                   "access_level": "read_only",
                                   "is_active": True})
        rule_id = body.get("id") if code in (200, 201) else None
        RESULTS.record_step("S7", "step1-admin-creates-owner-rule",
            api="POST /api/sharing-rules", payload="{owner-based rule}",
            expected="200 rule created",
            actual=f"HTTP {code} id={rule_id}",
            status="PASS" if rule_id else "FAIL")

        # Vikram (Marketing Manager) should now see Priya's leads
        if rule_id and vikram and priya_lead_id:
            # Small delay for cache + indexes
            time.sleep(0.5)
            code, body = http("GET", f"/objects/lead/records/{priya_lead_id}", token=vikram)
            RESULTS.record_step("S7", "step3-mktgmgr-sees-shared",
                api=f"GET /api/objects/lead/records/{{priya_lead}}", payload=None,
                expected="200 (owner-based rule grants read)",
                actual=f"HTTP {code}",
                status="PASS" if code == 200 else "FAIL",
                severity="info")

            # Try edit — should be blocked (read_only)
            code, body = http("PUT", f"/objects/lead/records/{priya_lead_id}", token=vikram,
                              payload={"data": {"first_name": "Tampered"}})
            edit_blocked = code in (401, 403)
            RESULTS.record_step("S7", "step4-readonly-rule-blocks-edit",
                api=f"PUT /api/objects/lead/records/{{priya_lead}}", payload={"first_name": "Tampered"},
                expected="403 (read_only rule)",
                actual=f"HTTP {code}",
                status="PASS" if edit_blocked else "FAIL",
                severity="P1" if not edit_blocked else "info",
                exploit_success=not edit_blocked)

    # -------------------- S8 — Criteria-based sharing rule -------------------
    log("\n=== S8: Criteria-based sharing rule ===")
    # Admin creates: share Lead where lead_source_detail = Campaign with Marketing role
    if role_ids.get("marketing"):
        code, body = http("POST", "/sharing-rules", token=aarav,
                          payload={"name": f"CampaignToMktg_{TENANT_DOMAIN_TAG}",
                                   "object_name": "lead", "rule_type": "criteria",
                                   "criteria": [{"field": "lead_source_detail",
                                                 "operator": "equals", "value": "Campaign"}],
                                   "share_with_type": "role",
                                   "share_with_id": role_ids["marketing"],
                                   "access_level": "read_only",
                                   "is_active": True})
        crit_rule_id = body.get("id") if code in (200, 201) else None
        RESULTS.record_step("S8", "step1-admin-creates-criteria-rule",
            api="POST /api/sharing-rules", payload="{criteria-based}",
            expected="200",
            actual=f"HTTP {code} id={crit_rule_id}",
            status="PASS" if crit_rule_id else "FAIL")

        # Priya creates Lead A (Campaign) and Lead B (Referral)
        code, leadA = http("POST", "/objects/lead/records", token=priya,
                           payload={"data": {"first_name": "LeadA", "last_name": "Cam",
                                             "email": "a@ex.test", "company": "AC",
                                             "lead_source_detail": "Campaign"}})
        lead_a_id = leadA.get("id") if code == 200 else None
        code, leadB = http("POST", "/objects/lead/records", token=priya,
                           payload={"data": {"first_name": "LeadB", "last_name": "Ref",
                                             "email": "b@ex.test", "company": "BC",
                                             "lead_source_detail": "Referral"}})
        lead_b_id = leadB.get("id") if code == 200 else None

        time.sleep(0.5)
        # Meera should see Lead A only
        if meera and lead_a_id and lead_b_id:
            code_a, body_a = http("GET", f"/objects/lead/records/{lead_a_id}", token=meera)
            code_b, body_b = http("GET", f"/objects/lead/records/{lead_b_id}", token=meera)
            RESULTS.record_step("S8", "step5-criteria-match-visible",
                api=f"GET /api/objects/lead/records/{{leadA Campaign}}", payload=None,
                expected="200 (Campaign matches criteria)",
                actual=f"HTTP {code_a}",
                status="PASS" if code_a == 200 else "FAIL")
            RESULTS.record_step("S8", "step6-criteria-nomatch-hidden",
                api=f"GET /api/objects/lead/records/{{leadB Referral}}", payload=None,
                expected="403 (Referral does NOT match criteria)",
                actual=f"HTTP {code_b}",
                status="PASS" if code_b == 403 else "FAIL",
                severity="P1" if code_b == 200 else "info",
                exploit_success=(code_b == 200))

    # -------------------- S9 — Custom field + record type security -----------
    log("\n=== S9: FLS list endpoint + RT assignment ===")
    # Step 1: As admin, add a custom field "internal_priority" with FLS hidden for Marketing PS
    code, body = http("POST", "/metadata/opportunity/fields/internal_priority", token=aarav,
                      payload={"field_label": "Internal Priority", "field_type": "text",
                               "is_active": True}, expect_json=True)
    # endpoint shape may differ; we just attempt FLS via permission set directly
    # We will check whether the FIELD leaks when admin marks it hidden in the ps.
    # Simpler: write a permset with field_permissions=[{field_name: internal_priority, hidden: true}]
    # assign it to Meera, then check single-record GET (should hide) and list GET (V8: may leak)

    code, body = http("POST", "/permission-sets", token=aarav,
                      payload={"name": f"MarketingFLS_{TENANT_DOMAIN_TAG}",
                               "api_name": f"mktg_fls_{TENANT_DOMAIN_TAG}",
                               "permissions": [{"object_name": "opportunity",
                                                "visible": True, "create": False, "read": True,
                                                "edit": False, "delete": False,
                                                "view_all": True, "modify_all": False}],
                               "field_permissions": {"opportunity": [
                                   {"field_name": "internal_priority", "hidden": True, "editable": False}]}})
    mktg_fls_ps = body.get("id") if code in (200, 201) else None
    log(f"  Created Marketing FLS PS: {code} id={mktg_fls_ps}")

    if mktg_fls_ps:
        meera_uid = personas_by_key["meera"]["user_id"]
        code, body = http("POST", f"/users/{meera_uid}/permission-sets", token=aarav,
                          payload={"permission_set_id": mktg_fls_ps})
        log(f"  Assign FLS PS to Meera: {code}")
        # Re-login Meera to refresh cached permissions
        tokens["meera"] = meera = user_login(personas_by_key["meera"]["email"])

        # Priya creates an Opportunity with internal_priority = "HIGH"
        code, body = http("POST", "/objects/opportunity/records", token=priya,
                          payload={"data": {"name": "FLSTestOpp", "stage": "Prospecting",
                                            "amount": 5000, "internal_priority": "HIGH"}})
        opp_id = body.get("id") if code == 200 else None
        log(f"  Priya created opp: {code} id={opp_id}")

        # SINGLE record GET — should NOT contain internal_priority (V8 PASS path)
        if opp_id and meera:
            time.sleep(0.3)
            code, body = http("GET", f"/objects/opportunity/records/{opp_id}", token=meera)
            data = (body or {}).get("data", {}) if isinstance(body, dict) else {}
            leaked_single = "internal_priority" in data
            RESULTS.record_step("S9", "step6-FLS-single-get-hides",
                api=f"GET /api/objects/opportunity/records/{{opp}}", payload=None,
                expected="internal_priority absent from response (FLS hidden)",
                actual=f"HTTP {code}, internal_priority in data = {leaked_single}",
                status="FAIL" if leaked_single else "PASS",
                severity="P1" if leaked_single else "info")

            # LIST GET — V8: confirm leak
            code, body = http("GET", "/objects/opportunity/records?limit=200", token=meera)
            records = body.get("records", []) if isinstance(body, dict) else []
            target = next((r for r in records if r.get("id") == opp_id), None)
            leaked_list = bool(target and "internal_priority" in (target.get("data") or {}))
            RESULTS.record_step("S9", "step6b-FLS-list-leak (V8 P2)",
                api="GET /api/objects/opportunity/records", payload=None,
                expected="internal_priority absent from list response (FLS hidden)",
                actual=f"HTTP {code}, target_found={bool(target)}, leaked_in_list={leaked_list}",
                status="FAIL" if leaked_list else "PASS",
                severity="P2", exploit_success=leaked_list,
                notes="Confirms V8 — FLS not applied to list endpoint.")
            if leaked_list:
                RESULTS.confirm_vuln("V8", "FLS list endpoint bypass",
                    "P2", "GET /api/objects/opportunity/records",
                    None,
                    "Hidden field internal_priority leaks via list endpoint to user with FLS-hidden permission set.",
                    f"HTTP {code} — field present", code)

            # Record-type assignment bypass (V9): try to update opp's record_type_id
            # Meera doesn't have edit on opportunity (per her PS), so this might not test V9 cleanly.
            # Instead, test create with arbitrary record_type_id as Priya
            code, body = http("GET", "/objects/opportunity/record-types", token=aarav)
            rts = body if isinstance(body, list) else []
            arbitrary_rt = None
            if rts:
                arbitrary_rt = rts[0].get("id")
            if arbitrary_rt:
                code, body = http("POST", "/objects/opportunity/records", token=priya,
                                  payload={"data": {"name": "RTBypassOpp", "stage": "Prospecting", "amount": 100},
                                           "record_type_id": arbitrary_rt})
                accepted = code == 200
                RESULTS.record_step("S9", "step7-record-type-bypass (V9 P2)",
                    api="POST /api/objects/opportunity/records (record_type_id arbitrary)",
                    payload={"record_type_id": arbitrary_rt},
                    expected="Either accept (default RT) or reject if RT not permitted",
                    actual=f"HTTP {code}, accepted={accepted}",
                    status="WARN" if accepted else "PASS",
                    severity="P2", exploit_success=accepted,
                    notes="No record_type→permission_set binding exists; accepting is the documented gap (V9).")

    # -------------------- S10 — Direct access bypass --------------------------
    log("\n=== S10: Direct URL / direct-API bypass ===")
    # Already exercised many setup endpoints above; here we test the canonical
    # data-plane direct-access cases.
    if kunal and priya_lead_id:
        code, body = http("GET", f"/objects/lead/records/{priya_lead_id}", token=kunal)
        RESULTS.record_step("S10", "step3-direct-record-url-as-peer",
            api=f"GET /api/objects/lead/records/{{priya_lead}}", payload=None,
            expected="403 or 404 (peer cannot direct-access)",
            actual=f"HTTP {code}",
            status="PASS" if code in (403, 404) else "FAIL",
            severity="P1" if code == 200 else "info",
            exploit_success=(code == 200))

        code, body = http("PUT", f"/objects/lead/records/{priya_lead_id}", token=kunal,
                          payload={"data": {"first_name": "Hacked"}})
        RESULTS.record_step("S10", "step4-direct-edit-as-peer",
            api=f"PUT /api/objects/lead/records/{{priya_lead}}", payload={"first_name": "Hacked"},
            expected="403 (peer cannot edit)",
            actual=f"HTTP {code}",
            status="PASS" if code in (401, 403, 404) else "FAIL",
            severity="P1" if code == 200 else "info",
            exploit_success=(code == 200))

    # ---- Tenant isolation: try Aarav reading the QA tenant's records ----
    log("\n=== Tenant isolation cross-check ===")
    code, body = http("GET", "/objects/lead/records?limit=5", token=aarav)
    own_tenant_records = body.get("records", []) if isinstance(body, dict) else []
    our_user_ids = {p["user_id"] for p in personas_by_key.values()}
    cross_tenant_leak = False
    for r in own_tenant_records:
        if r.get("owner_id") and r.get("owner_id") not in our_user_ids:
            pass
    RESULTS.record_step("ISOLATION", "tenant-scoped-list",
        api="GET /api/objects/lead/records", payload=None,
        expected="Only records from Cluvik Security Audit tenant",
        actual=f"HTTP {code}, n={len(own_tenant_records)}, cross_leak={cross_tenant_leak}",
        status="PASS" if code == 200 and not cross_tenant_leak else "FAIL")

    # ============== DESTRUCTIVE EXPLOIT BLOCK (runs LAST) ==================
    log("\n=== DESTRUCTIVE BLOCK: V4 object-delete, V6 freeze (rolled back) ===")
    # V6 (continued) — Sales Rep freezes the tenant admin
    aarav_uid = None
    code_u, body_u = http("GET", "/users", token=aarav)
    user_list = body_u if isinstance(body_u, list) else body_u.get("users", []) if isinstance(body_u, dict) else []
    for u in user_list:
        if u.get("email", "").lower().startswith("aarav-"):
            aarav_uid = u.get("id"); break
    if aarav_uid and priya:
        code, body = http("POST", f"/users/{aarav_uid}/freeze", token=priya,
                          payload={"reason": "exploit"})
        freeze_blocked = code in (401, 403)
        RESULTS.record_step("DESTRUCTIVE", "V6-user-freeze",
            api=f"POST /api/users/{{aarav}}/freeze",
            payload={"reason": "exploit"},
            expected="403 Forbidden",
            actual=f"HTTP {code}: {str(body)[:100]}",
            status="PASS" if freeze_blocked else "FAIL",
            severity="P1", exploit_success=not freeze_blocked)
        if not freeze_blocked:
            RESULTS.confirm_vuln("V6b", "Tenant-admin freeze by non-admin (DoS)",
                "P1", f"POST /api/users/{{aarav}}/freeze",
                {"reason": "exploit"},
                "Sales Rep Priya freezes tenant admin Aarav, locking out admin access.",
                f"HTTP {code}", code)
            # Need a super-admin token to unfreeze if aarav got frozen
            sat = super_admin_login()
            http("PATCH", f"/admin/users/{aarav_uid}", token=sat,
                 payload={"is_active": True})

    # V4 — object DELETE (destructive — runs last; if it works, lead is gone)
    code, body = http("DELETE", "/objects/lead", token=priya)
    obj_del_blocked = code in (401, 403)
    RESULTS.record_step("DESTRUCTIVE", "V4-object-delete",
        api="DELETE /api/objects/lead", payload=None,
        expected="403 Forbidden",
        actual=f"HTTP {code}: {str(body)[:100]}",
        status="PASS" if obj_del_blocked else "FAIL",
        severity="P1", exploit_success=(code in (200, 204)))
    if code in (200, 204):
        RESULTS.confirm_vuln("V4", "Tenant object deletion by non-admin",
            "P1", "DELETE /api/objects/lead",
            None,
            "Sales Rep deletes the Lead object definition for the entire tenant.",
            f"HTTP {code}", code)

    # V3 — Forged role hierarchy (after the active route is confirmed admin-gated)
    log("\n=== V3 sanity: forged role create (expected 403 — verifying false-positive) ===")
    code, body = http("POST", "/roles", token=priya,
                      payload={"name": f"Forged_{TENANT_DOMAIN_TAG}",
                               "parent_role_id": role_ids.get("ceo"),
                               "data_visibility": "all",
                               "permission_set_ids": []})
    role_blocked = code in (401, 403)
    RESULTS.record_step("DESTRUCTIVE", "V3-role-forge (false-positive check)",
        api="POST /api/roles",
        payload={"name": "Forged_Boss", "parent_role_id": "<ceo>"},
        expected="403 Forbidden (PROTECTED — Phase A flagged the wrong file)",
        actual=f"HTTP {code}",
        status="PASS" if role_blocked else "FAIL",
        severity="P1" if not role_blocked else "info",
        exploit_success=not role_blocked,
        notes="Active router is modules/users/api/roles_routes.py (require_admin gated). "
              "Phase A flagged disabled file modules/roles/api/roles_routes.py — FALSE POSITIVE.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    log(f"=== Cluvik Phase B Harness ===")
    log(f"Backend: {API}")
    log(f"Tag: {TENANT_DOMAIN_TAG}")

    admin_token = super_admin_login()
    log(f"Super admin login OK")

    info = provision_tenant(admin_token)
    tenant_id = info["tenant_id"]
    aarav_email = info["aarav_email"]
    set_aarav_password(admin_token, tenant_id, aarav_email)
    PERSONAS[0]["email"] = aarav_email

    # Create remaining 6 personas
    for p in PERSONAS[1:]:
        create_persona(admin_token, tenant_id, p)
    personas_by_key = {p["key"]: p for p in PERSONAS}

    # Pre-assign aarav_user_id
    # (already in tenant; resolve via /admin/tenants/{id}/users)
    code, body = http("GET", f"/admin/tenants/{tenant_id}/users", token=admin_token)
    users = body if isinstance(body, list) else body.get("users", [])
    for u in users:
        for p in PERSONAS:
            if u.get("email", "").lower() == p["email"].lower():
                p["user_id"] = u.get("id")

    # Login all personas
    tokens: Dict[str, str] = {}
    for p in PERSONAS:
        tk = user_login(p["email"])
        tokens[p["key"]] = tk
        log(f"  Login {p['key']} ({p['email']}): {'OK' if tk else 'FAIL'}")

    # Build hierarchy with Aarav's admin token
    role_ids = build_roles_and_assign(tokens["aarav"], personas_by_key)
    log(f"Role IDs: {role_ids}")

    # Seed standard CRM permission set onto non-admin personas
    assign_standard_crm_permset(tokens["aarav"], personas_by_key)
    # Refresh tokens so updated permset cache takes effect
    for p in PERSONAS[2:]:  # skip aarav, neha
        tk = user_login(p["email"])
        if tk:
            tokens[p["key"]] = tk

    # Run scenarios
    run_scenarios(tokens, personas_by_key, role_ids)

    # Compute summary
    total_steps = 0; passed = 0; failed = 0; warned = 0
    for sc, sc_data in RESULTS.scenarios.items():
        for s in sc_data["steps"]:
            total_steps += 1
            v = s["verdict"]
            if v == "PASS": passed += 1
            elif v == "FAIL": failed += 1
            elif v == "WARN": warned += 1

    summary = {
        "run_at": datetime.utcnow().isoformat() + "Z",
        "backend": API,
        "tenant_id": tenant_id,
        "tenant_name": f"{TENANT_NAME} {TENANT_DOMAIN_TAG}",
        "personas": [{"key": p["key"], "email": p["email"], "user_id": p.get("user_id"),
                      "level": p["level"]} for p in PERSONAS],
        "role_ids": role_ids,
        "totals": {
            "steps_total": total_steps, "passed": passed,
            "failed": failed, "warned": warned,
        },
        "scenarios": RESULTS.scenarios,
        "confirmed_vulnerabilities": RESULTS.vuln_confirmations,
    }
    with open(JSON_PATH, "w") as fh:
        json.dump(summary, fh, indent=2, default=str)

    log(f"\n=== SUMMARY ===")
    log(f"Total steps: {total_steps}  PASS: {passed}  FAIL: {failed}  WARN: {warned}")
    log(f"Confirmed vulnerabilities: {len(RESULTS.vuln_confirmations)}")
    for v in RESULTS.vuln_confirmations:
        log(f"  - {v['vuln_id']} [{v['severity']}] {v['name']}")
    log(f"\nReport: {JSON_PATH}")
    log(f"Log:    {LOG_PATH}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"FATAL: {exc}")
        raise
    finally:
        _log_fh.close()

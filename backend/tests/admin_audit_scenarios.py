"""Live audit of module enforcement across 3 minimal-plan tenants.

Creates 3 plans + 3 tenants, activates each admin via DB direct,
logs in, checks /api/runtime/shell + direct API attempts to disabled apps.

Run: python -m backend.tests.admin_audit_scenarios
"""
from __future__ import annotations

import asyncio, json, os, sys, time, uuid
from typing import Any, Dict, List, Optional
import httpx
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext

API = os.environ.get("API_URL", "http://127.0.0.1:8001")
MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME", "crm_database")
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

SUPER_EMAIL = "superadmin@example.com"
SUPER_PASS = "admin123"
SET_PASS = "TestPass123!"


async def sup_login(client: httpx.AsyncClient) -> str:
    r = await client.post("/api/admin/login",
                          json={"email": SUPER_EMAIL, "password": SUPER_PASS})
    r.raise_for_status()
    return r.json()["access_token"]


async def create_plan(client: httpx.AsyncClient, tok: str, *, name, api_name, modules):
    body = {
        "name": name, "api_name": api_name,
        "description": f"E2E audit — {name}",
        "billing_type": "RECURRING",
        "price_monthly": 0, "price_yearly": 0,
        "seat_limit": 5, "storage_limit_mb": 512, "api_limit_daily": 1000,
        "default_modules": modules, "enabled_modules": modules,
        "is_active": True, "is_public": True,
    }
    r = await client.post("/api/admin/plans", json=body,
                          headers={"Authorization": f"Bearer {tok}"})
    if r.status_code not in (200, 201):
        print("  plan create fail:", r.status_code, r.text[:200])
        # Maybe already exists → get it
        r2 = await client.get("/api/admin/plans", headers={"Authorization": f"Bearer {tok}"})
        plans = r2.json() if isinstance(r2.json(), list) else r2.json().get("plans", [])
        for p in plans:
            if not isinstance(p, dict):
                continue
            if p.get("api_name") == api_name or p.get("name") == name:
                return p
        return None
    return r.json()


async def create_tenant(client: httpx.AsyncClient, tok: str, *, name, subdomain, admin_email, plan):
    t0 = time.time()
    r = await client.post("/api/admin/tenants", json={
        "tenant_name": name, "organization_name": name + " Inc",
        "subdomain": subdomain, "industry": "Technology",
        "admin_email": admin_email, "admin_first_name": "Audit",
        "admin_last_name": "Admin", "plan": plan,
    }, headers={"Authorization": f"Bearer {tok}"}, timeout=300)
    dt = time.time() - t0
    if r.status_code not in (200, 201):
        print(f"  tenant create fail {r.status_code}: {r.text[:300]}")
        return None, dt
    body = r.json()
    timing = body.get("_timing_ms") or {}
    if timing:
        print(f"  step timings (ms): {timing}")
    return body, dt


async def activate_admin(db, email):
    """Manually set the admin's password so we can login."""
    await db.users.update_one(
        {"email": email},
        {"$set": {"is_active": True,
                  "password_hash": pwd.hash(SET_PASS),
                  "account_status": "active"}},
    )


async def tenant_login(client: httpx.AsyncClient, email: str):
    r = await client.post("/api/auth/login", json={"email": email, "password": SET_PASS},
                          timeout=60)
    if r.status_code != 200:
        print(f"    login fail {r.status_code}: {r.text[:200]}")
        return None
    return r.json()


async def fetch_shell(client: httpx.AsyncClient, tok: str) -> dict:
    r = await client.get("/api/runtime/shell",
                         headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    return r.json() if r.status_code == 200 else {"error": r.status_code}


async def probe(client: httpx.AsyncClient, tok: str, path: str) -> int:
    try:
        r = await client.get(path, headers={"Authorization": f"Bearer {tok}"}, timeout=15)
        return r.status_code
    except Exception as e:
        return -1


async def run():
    mongo = AsyncIOMotorClient(MONGO_URL)
    db = mongo[DB_NAME]
    async with httpx.AsyncClient(base_url=API, timeout=120) as c:
        tok = await sup_login(c)

        scenarios = [
            {"plan_name": "App Only Plan",   "plan_api": "app_only_audit",
             "modules": ["chatbot_manager", "form_builder"],
             "admin_email": f"audit-app-{int(time.time())}@example.com",
             "subdomain": f"appa-{int(time.time())}"},
            {"plan_name": "Chatbot Only Plan", "plan_api": "chatbot_only_audit",
             "modules": ["chatbot_manager"],
             "admin_email": f"audit-cb-{int(time.time())+1}@example.com",
             "subdomain": f"cba-{int(time.time())+1}"},
            {"plan_name": "Form Builder Only Plan", "plan_api": "form_only_audit",
             "modules": ["form_builder"],
             "admin_email": f"audit-fb-{int(time.time())+2}@example.com",
             "subdomain": f"fba-{int(time.time())+2}"},
        ]

        results = []
        for s in scenarios:
            print(f"\n===== {s['plan_name']} ({s['modules']}) =====")
            plan = await create_plan(c, tok, name=s["plan_name"], api_name=s["plan_api"],
                                     modules=s["modules"])
            print(f"  plan ok: api_name={plan.get('api_name') if plan else 'none'}")

            tenant, dt = await create_tenant(c, tok, name=s["plan_name"] + " Co",
                                              subdomain=s["subdomain"],
                                              admin_email=s["admin_email"],
                                              plan=plan.get("api_name") if plan else s["plan_api"])
            print(f"  tenant create took {dt:.1f}s")
            if not tenant:
                continue
            tid = tenant["id"]

            await activate_admin(db, s["admin_email"])
            login = await tenant_login(c, s["admin_email"])
            if not login:
                continue
            utok = login.get("token") or login.get("access_token")
            print(f"  login landing: {login.get('default_landing_page')} / app={login.get('default_app_code')}")

            shell = await fetch_shell(c, utok)
            launcher = [a.get("app_code") for a in shell.get("launcherItems", [])]
            default_landing = shell.get("defaultLandingApp")
            print(f"  shell launcher: {launcher}")
            print(f"  shell default: {default_landing.get('app_code') if default_landing else None}")

            # Probe disabled-module APIs
            probes = {
                "crm_platform_records":     "/api/crm/leads",
                "sales_console_records":    "/api/platform/records?object_name=lead",
                "task_manager":             "/api/task-manager/tasks",
                "flow_builder":             "/api/flows",
                "schema_builder":           "/api/objects",
                "app_manager":              "/api/app-manager/apps",
                "booking":                  "/api/booking/services",
                "docflow":                  "/api/docflow/templates",
                "chatbot_manager":          "/api/chatbot-manager/bots",
                "form_builder":             "/api/form-builder/forms",
            }
            probe_results = {}
            for label, p in probes.items():
                probe_results[label] = await probe(c, utok, p)

            expected_allowed = set(s["modules"])
            print(f"  API probes (expected allowed: {sorted(expected_allowed)}):")
            for k, code in probe_results.items():
                allowed = (code in (200, 404))  # 200/404 = route passed the gate
                blocked = (code == 403)
                should_allow = (k in expected_allowed or k == "sales_console_records")
                marker = "✅" if ((should_allow and allowed) or (not should_allow and blocked)) else "❌"
                note = "(HTTP=" + str(code) + ")"
                print(f"    {marker} {k:25s} {note}  should_allow={should_allow}  got_blocked={blocked}")

            results.append({"scenario": s["plan_name"], "tenant_id": tid,
                            "creation_time_s": round(dt, 2),
                            "launcher": launcher,
                            "default_landing_page": login.get("default_landing_page"),
                            "default_app_code": login.get("default_app_code"),
                            "probes": probe_results})

            # Cleanup in the background (don't wait)
            asyncio.create_task(c.delete(f"/api/admin/tenants/{tid}",
                                         headers={"Authorization": f"Bearer {tok}"},
                                         timeout=120))

        os.makedirs("/app/test_reports", exist_ok=True)
        with open("/app/test_reports/admin_audit_scenarios_before.json", "w") as f:
            json.dump(results, f, default=str, indent=2)
        print("\nSaved to /app/test_reports/admin_audit_scenarios_before.json")


if __name__ == "__main__":
    asyncio.run(run())

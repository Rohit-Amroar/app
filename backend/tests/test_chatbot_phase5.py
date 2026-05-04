"""Phase 5 Chatbot Manager backend regression tests.

Covers: skills CRUD, actions CRUD + test fire + logs, handoff events,
governance state machine, audit logs, and analytics summary rollup.
Tenant isolation is also validated where alternate tenants exist.
"""
import os
import json
import uuid
import pytest
import requests

BASE_URL = os.environ.get("PHASE5_TEST_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"

PRIMARY = {"email": "testuser@emergent.com", "password": "Test123!"}
SECOND = {"email": "test@gmail.com", "password": "test123"}


def _login(creds):
    for attempt in range(3):
        try:
            r = requests.post(f"{API}/auth/login", json=creds, timeout=60)
            if r.status_code == 200:
                return r.json().get("access_token") or r.json().get("token")
            return None
        except requests.exceptions.RequestException:
            if attempt == 2:
                return None
    return None


@pytest.fixture(scope="module")
def primary_token():
    tok = _login(PRIMARY)
    if not tok:
        pytest.skip("Primary login failed")
    return tok


@pytest.fixture(scope="module")
def primary_headers(primary_token):
    return {"Authorization": f"Bearer {primary_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def bot_id(primary_headers):
    name = f"TEST_Phase5_{uuid.uuid4().hex[:6]}"
    r = requests.post(f"{API}/chatbot-manager/bots",
                      headers=primary_headers,
                      json={"name": name, "description": "phase5 e2e", "personality": "helpful"},
                      timeout=30)
    assert r.status_code == 201, f"create bot failed: {r.status_code} {r.text}"
    bid = r.json()["id"]
    yield bid
    # cleanup
    requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=primary_headers, timeout=30)


# ---------------- SKILLS ----------------
class TestSkills:
    def test_list_skills_empty(self, primary_headers, bot_id):
        r = requests.get(f"{API}/chatbot-manager/bots/{bot_id}/skills", headers=primary_headers, timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_skills_full_crud(self, primary_headers, bot_id):
        # create
        r = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/skills",
                          headers=primary_headers,
                          json={"name": "TEST_Skill", "skill_type": "knowledge", "config": {}},
                          timeout=30)
        assert r.status_code == 201, r.text
        sk = r.json()
        assert sk["name"] == "TEST_Skill"
        assert sk["skill_type"] == "knowledge"
        sid = sk["id"]
        # update
        r2 = requests.put(f"{API}/chatbot-manager/bots/{bot_id}/skills/{sid}",
                          headers=primary_headers,
                          json={"name": "TEST_Skill_Updated"},
                          timeout=30)
        assert r2.status_code == 200, r2.text
        assert r2.json()["name"] == "TEST_Skill_Updated"
        # GET to confirm persistence
        rg = requests.get(f"{API}/chatbot-manager/bots/{bot_id}/skills", headers=primary_headers, timeout=30)
        assert any(s["id"] == sid and s["name"] == "TEST_Skill_Updated" for s in rg.json())
        # delete
        rd = requests.delete(f"{API}/chatbot-manager/bots/{bot_id}/skills/{sid}", headers=primary_headers, timeout=30)
        assert rd.status_code == 204


# ---------------- ACTIONS ----------------
class TestActions:
    def test_action_create_test_logs(self, primary_headers, bot_id):
        r = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/actions",
                          headers=primary_headers,
                          json={"name": "TEST_Webhook", "action_type": "webhook",
                                "config": {"url": "https://example.com", "method": "POST"}},
                          timeout=30)
        assert r.status_code == 201, r.text
        aid = r.json()["id"]
        # fire test
        rt = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/actions/{aid}/test",
                           headers=primary_headers, json={}, timeout=60)
        assert rt.status_code in (200, 201), rt.text
        body = rt.json()
        # Either success bool/status or error_message field expected
        assert any(k in body for k in ("success", "status", "result", "http_status", "error_message"))
        # logs
        rl = requests.get(f"{API}/chatbot-manager/bots/{bot_id}/action-logs",
                          headers=primary_headers, timeout=30)
        assert rl.status_code == 200
        logs = rl.json()
        assert isinstance(logs, list)
        assert any(l.get("action_id") == aid for l in logs), "expected log row for fired action"


# ---------------- HANDOFF ----------------
class TestHandoff:
    def test_handoff_create_resolve(self, primary_headers, bot_id):
        r = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/handoff-events",
                          headers=primary_headers,
                          json={"conversation_id": str(uuid.uuid4()),
                                "handoff_type": "live", "reason": "user_request"},
                          timeout=30)
        assert r.status_code == 201, r.text
        ev = r.json()
        eid = ev["id"]
        rr = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/handoff-events/{eid}/resolve",
                           headers=primary_headers, json={"resolution_notes": "done"}, timeout=30)
        assert rr.status_code == 200, rr.text
        body = rr.json()
        ev_resolved = body.get("event") or body
        status_val = ev_resolved.get("handoff_status") or ev_resolved.get("status")
        assert status_val in ("resolved", "completed", "closed", "abandoned"), body


# ---------------- GOVERNANCE ----------------
class TestGovernance:
    def test_state_machine_and_audit(self, primary_headers, bot_id):
        # request review (draft -> pending_review)
        r1 = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/review/request",
                           headers=primary_headers, json={"notes": "TEST review"}, timeout=30)
        assert r1.status_code == 200, r1.text
        # invalid: requesting again should 409
        r_invalid = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/review/request",
                                  headers=primary_headers, json={"notes": "again"}, timeout=30)
        assert r_invalid.status_code == 409, f"expected 409, got {r_invalid.status_code}"
        # approve (pending_review -> published)
        r2 = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/review/approve",
                           headers=primary_headers, json={"notes": "ok"}, timeout=30)
        assert r2.status_code == 200, r2.text
        # invalid reject after publish
        r_reject = requests.post(f"{API}/chatbot-manager/bots/{bot_id}/review/reject",
                                 headers=primary_headers, json={"notes": "n"}, timeout=30)
        assert r_reject.status_code == 409
        # audit logs
        ra = requests.get(f"{API}/chatbot-manager/bots/{bot_id}/audit-logs",
                          headers=primary_headers, timeout=30)
        assert ra.status_code == 200, ra.text
        actions = [l.get("action_type") or l.get("action") for l in ra.json()]
        assert any("review" in (a or "") for a in actions), f"no review entry in audit: {actions}"


# ---------------- ANALYTICS ----------------
class TestAnalytics:
    def test_analytics_summary_shape(self, primary_headers, bot_id):
        r = requests.get(f"{API}/chatbot-manager/bots/{bot_id}/analytics/summary",
                         headers=primary_headers, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        for key in ("intents", "fallback_topics", "actions", "handoffs", "crm"):
            assert key in data, f"missing field: {key}"


# ---------------- TENANT ISOLATION ----------------
class TestTenantIsolation:
    def test_other_tenant_cannot_read(self, bot_id):
        tok2 = _login(SECOND)
        if not tok2:
            pytest.skip("Second tenant login unavailable")
        h2 = {"Authorization": f"Bearer {tok2}"}
        r = requests.get(f"{API}/chatbot-manager/bots/{bot_id}", headers=h2, timeout=30)
        # 404 (not visible) or 403 (no module access) acceptable, NOT 200
        assert r.status_code in (403, 404), f"tenant leak: got {r.status_code}"
        rs = requests.get(f"{API}/chatbot-manager/bots/{bot_id}/skills", headers=h2, timeout=30)
        assert rs.status_code in (403, 404), f"tenant skills leak: {rs.status_code}"

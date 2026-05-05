"""Phase 6 D+F — Pre-chat gate + Test Console backend tests.

Covers:
- test-chat creates & reuses conversations on a DRAFT bot (no publishing)
- pre-chat gate filters by capture_mode, validates regex, persists valid
  prechat into collected_data
- public chat pre-chat gate obeys capture_mode filtering
- multi-turn flow on test-chat (ask_field → end with template)
- test-chat/reset with and without conversation_id
- tenant isolation on test-chat (cross-tenant 404)
- empty-flow legacy regression on public chat
"""
import os
import time
import uuid
import pytest
import requests

BASE_URL = os.environ.get("PHASE6_TEST_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"
PRIMARY = {"email": "testuser@emergent.com", "password": "Test123!"}
SECONDARY = {"email": "admin@democorp.com", "password": "DemoPass123!"}


def _login(creds):
    for _ in range(3):
        try:
            r = requests.post(f"{API}/auth/login", json=creds, timeout=60)
            if r.status_code == 200:
                j = r.json()
                return j.get("access_token") or j.get("token")
        except requests.exceptions.RequestException:
            time.sleep(1)
    return None


@pytest.fixture(scope="module")
def headers():
    tok = _login(PRIMARY)
    if not tok:
        pytest.skip("Primary login failed")
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def secondary_headers():
    tok = _login(SECONDARY)
    if not tok:
        pytest.skip("Secondary login failed")
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _make_bot(headers, **overrides):
    payload = {
        "name": f"TEST_Phase6DF_{uuid.uuid4().hex[:6]}",
        "description": "phase6 D+F",
        "personality": "helpful",
    }
    payload.update(overrides)
    r = requests.post(f"{API}/chatbot-manager/bots", headers=headers, json=payload, timeout=30)
    assert r.status_code == 201, f"create failed: {r.status_code} {r.text}"
    return r.json()["id"]


# ───────────────────────── Pre-chat gate — test-chat ─────────────────────────
class TestPreChatGateTestChat:
    @pytest.fixture(scope="class")
    def bot_id(self, headers):
        bid = _make_bot(headers)
        # Configure pre-chat: one pre_chat field + one conversational-only field
        fields = [
            {"name": "customer_email", "label": "Email", "type": "email",
             "required": True, "capture_mode": "pre_chat",
             "validation": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"},
            {"name": "feedback", "label": "Feedback", "type": "text",
             "required": False, "capture_mode": "conversational"},
        ]
        r = requests.put(
            f"{API}/chatbot-manager/bots/{bid}", headers=headers,
            json={"pre_chat_form_enabled": True, "pre_chat_form_fields": fields},
            timeout=30,
        )
        assert r.status_code == 200, r.text
        yield bid
        requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)

    def test_no_prechat_data_returns_requires_prechat(self, headers, bot_id):
        r = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers, json={"content": "hi"}, timeout=30,
        )
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("requires_prechat") is True
        fields = j.get("prechat_fields") or []
        names = [f.get("name") for f in fields]
        # Only pre_chat-mode field — conversational-only must be excluded
        assert "customer_email" in names
        assert "feedback" not in names, f"conversational field leaked: {names}"
        assert j.get("conversation_id")

    def test_invalid_email_rejected(self, headers, bot_id):
        r = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers,
            json={"content": "hi", "prechat_data": {"customer_email": "not-an-email"}},
            timeout=30,
        )
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("requires_prechat") is True
        assert "customer_email" in (j.get("invalid") or [])

    def test_valid_email_persists_and_continues(self, headers, bot_id):
        r = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers,
            json={"content": "hi there",
                  "prechat_data": {"customer_email": "abc@example.com"}},
            timeout=30,
        )
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("requires_prechat") is False, f"unexpected gate: {j}"
        vars_ = (j.get("debug") or {}).get("variables") or {}
        assert vars_.get("customer_email") == "abc@example.com", \
            f"variable not persisted: {vars_}"
        assert j.get("conversation_id")


# ───────────────────────── Pre-chat gate — PUBLIC chat ─────────────────────────
class TestPreChatGatePublic:
    @pytest.fixture(scope="class")
    def bot_id(self, headers):
        bid = _make_bot(headers)
        fields = [
            {"name": "customer_email", "label": "Email", "type": "email",
             "required": True, "capture_mode": "pre_chat",
             "validation": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"},
            {"name": "notes", "label": "Notes", "type": "text",
             "required": True, "capture_mode": "conversational"},
        ]
        # Add a trivial intent so governance can approve something
        intent_id = str(uuid.uuid4())
        requests.put(
            f"{API}/chatbot-manager/bots/{bid}", headers=headers,
            json={
                "pre_chat_form_enabled": True,
                "pre_chat_form_fields": fields,
                "intents": [{"id": intent_id, "name": "Greet",
                             "description": "greet", "example_phrases": ["hi"],
                             "enabled": True, "flow_definition": {}}],
            },
            timeout=30,
        )
        # Publish via governance
        rr = requests.post(f"{API}/chatbot-manager/bots/{bid}/review/request",
                           headers=headers, json={"notes": "x"}, timeout=30)
        assert rr.status_code == 200, rr.text
        ra = requests.post(f"{API}/chatbot-manager/bots/{bid}/review/approve",
                           headers=headers, json={"notes": "ok"}, timeout=30)
        assert ra.status_code == 200, ra.text
        yield bid
        requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)

    def test_public_chat_gate_filters_capture_mode(self, bot_id):
        r = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/chat",
            json={"content": "hi"}, timeout=30,
        )
        assert r.status_code == 200, r.text
        j = r.json()
        # public may return requires_prechat or pre_chat_required depending on impl
        requires = j.get("requires_prechat") or j.get("pre_chat_required")
        assert requires, f"expected public chat to gate, got: {j}"
        fields = j.get("prechat_fields") or j.get("pre_chat_fields") or []
        names = [f.get("name") for f in fields]
        assert "customer_email" in names
        assert "notes" not in names, \
            f"conversational field leaked into public gate: {names}"


# ───────────────────────── Full test-chat flow multi-turn ─────────────────────────
class TestTestChatFullFlow:
    @pytest.fixture(scope="class")
    def bot_id(self, headers):
        bid = _make_bot(headers)
        intent_id = str(uuid.uuid4())
        flow = {
            "start_id": "n0",
            "nodes": [
                {"id": "n0", "type": "start", "next": "n1"},
                {"id": "n1", "type": "send_message",
                 "config": {"text": "Let me check your order."}, "next": "n2"},
                {"id": "n2", "type": "ask_field",
                 "config": {"variable": "customer_email",
                            "prompt": "What is your email?"},
                 "next": "n3"},
                {"id": "n3", "type": "end",
                 "config": {"closing_message": "Thanks, {{customer_email}}!"}},
            ],
        }
        intent = {"id": intent_id, "name": "OrderStatus",
                  "description": "Track order",
                  "example_phrases": ["track my order", "where is my order",
                                      "order status"],
                  "enabled": True, "flow_definition": {}}
        r = requests.put(f"{API}/chatbot-manager/bots/{bid}", headers=headers,
                         json={"intents": [intent]}, timeout=30)
        assert r.status_code == 200, r.text
        # Save flow
        r2 = requests.put(
            f"{API}/chatbot-manager/bots/{bid}/intents/{intent_id}/flow",
            headers=headers, json={"flow_definition": flow}, timeout=30,
        )
        assert r2.status_code == 200, r2.text
        # NOTE: do NOT publish — test-chat should work on DRAFT
        yield bid
        requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)

    def test_multi_turn_on_draft_bot(self, headers, bot_id):
        # Turn 1
        r1 = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers, json={"content": "track my order"}, timeout=60,
        )
        assert r1.status_code == 200, r1.text
        j1 = r1.json()
        cid = j1.get("conversation_id")
        assert cid
        text1 = (j1.get("message") or "").lower()
        assert "email" in text1, f"expected email prompt, got: {text1!r}"
        debug1 = j1.get("debug") or {}
        trace1 = debug1.get("flow_trace") or []
        trace_types1 = {n.get("type") for n in trace1 if isinstance(n, dict)}
        # Accept either node-objects or id strings — cover both
        if not trace_types1:
            trace_types1 = set(trace1) if trace1 else set()
        assert any(t in ("start", "send_message", "ask_field") for t in trace_types1), \
            f"expected flow_trace to contain at least one of start/send_message/ask_field, got: {trace1}"

        # Turn 2 — answer with email
        r2 = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers,
            json={"content": "abc@x.com", "conversation_id": cid},
            timeout=60,
        )
        assert r2.status_code == 200, r2.text
        j2 = r2.json()
        text2 = (j2.get("message") or "").lower()
        assert "abc@x.com" in text2 or "thanks" in text2, \
            f"end-node template not rendered: {text2!r}"
        vars_ = (j2.get("debug") or {}).get("variables") or {}
        assert vars_.get("customer_email") == "abc@x.com", \
            f"variable not captured: {vars_}"
        trace2 = (j2.get("debug") or {}).get("flow_trace") or []
        trace_types2 = {n.get("type") for n in trace2 if isinstance(n, dict)}
        if not trace_types2:
            trace_types2 = set(trace2) if trace2 else set()
        # 'end' should appear on turn 2
        assert "end" in trace_types2, \
            f"expected 'end' node in turn-2 trace, got: {trace2}"


# ───────────────────────── Reset endpoint ─────────────────────────
class TestTestChatReset:
    @pytest.fixture(scope="class")
    def bot_id(self, headers):
        bid = _make_bot(headers)
        yield bid
        requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)

    def test_reset_single_conversation(self, headers, bot_id):
        r1 = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers, json={"content": "hello"}, timeout=30,
        )
        assert r1.status_code == 200
        cid = r1.json().get("conversation_id")
        assert cid

        r2 = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat/reset",
            headers=headers, params={"conversation_id": cid}, timeout=30,
        )
        assert r2.status_code == 200, r2.text
        body = r2.json()
        assert body.get("deleted", 0) >= 1

        # Reusing the id should 404 now
        r3 = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
            headers=headers,
            json={"content": "x", "conversation_id": cid}, timeout=30,
        )
        assert r3.status_code == 404, f"deleted conv should 404, got {r3.status_code} {r3.text}"

    def test_reset_all_for_bot(self, headers, bot_id):
        # Create two more
        for _ in range(2):
            r = requests.post(
                f"{API}/chatbot-manager/bots/{bot_id}/test-chat",
                headers=headers, json={"content": "x"}, timeout=30,
            )
            assert r.status_code == 200
        r2 = requests.post(
            f"{API}/chatbot-manager/bots/{bot_id}/test-chat/reset",
            headers=headers, timeout=30,
        )
        assert r2.status_code == 200, r2.text
        assert r2.json().get("deleted", 0) >= 2


# ───────────────────────── Tenant isolation ─────────────────────────
class TestTestChatTenantIsolation:
    def test_cross_tenant_test_chat_returns_404(self, headers, secondary_headers):
        bid = _make_bot(headers)
        try:
            r = requests.post(
                f"{API}/chatbot-manager/bots/{bid}/test-chat",
                headers=secondary_headers, json={"content": "hi"}, timeout=30,
            )
            assert r.status_code == 404, f"expected 404 cross-tenant, got {r.status_code} {r.text}"
        finally:
            requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)


# ───────────────────────── Regression: empty flow public chat ─────────────────────────
class TestEmptyFlowRegression:
    def test_public_chat_no_flow_still_200(self, headers):
        bid = _make_bot(headers)
        try:
            intent_id = str(uuid.uuid4())
            requests.put(
                f"{API}/chatbot-manager/bots/{bid}", headers=headers,
                json={"intents": [{"id": intent_id, "name": "Greet",
                                   "description": "greet",
                                   "example_phrases": ["hi"], "enabled": True,
                                   "flow_definition": {}}]},
                timeout=30,
            )
            rr = requests.post(f"{API}/chatbot-manager/bots/{bid}/review/request",
                               headers=headers, json={"notes": "x"}, timeout=30)
            assert rr.status_code == 200, rr.text
            ra = requests.post(f"{API}/chatbot-manager/bots/{bid}/review/approve",
                               headers=headers, json={"notes": "ok"}, timeout=30)
            assert ra.status_code == 200, ra.text
            rc = requests.post(f"{API}/chatbot-manager/bots/{bid}/chat",
                               json={"content": "hi"}, timeout=60)
            assert rc.status_code == 200, rc.text
            assert rc.json().get("conversation_id")
        finally:
            requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)

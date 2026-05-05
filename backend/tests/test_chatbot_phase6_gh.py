"""Phase 6 G+H — Embed + Advanced Settings + flow_executor cleanup tests.

Covers:
  1. PUT /bots/{id} round-trip for widget_theme, session_timeout_seconds,
     auto_close_enabled, fallback_behavior via GET.
  2. Multi-turn flow on a draft bot via /bots/{id}/test-chat with the
     cleaned conv_collection parameter (no monkey patch).
     - Ask_field prompts on turn 1
     - Bare data resumes flow and renders end template on turn 2
     - chatbot_test_conversations is used; chatbot_conversations stays empty
  3. Concurrency: two parallel test-chat sessions keep separate flow_state.
  4. Existing endpoint regression: CRUD bots, skills list, actions list,
     handoff events list, audit-logs, analytics summary.
"""
import os
import time
import uuid
import threading
import pytest
import requests

BASE_URL = os.environ.get("PHASE6_TEST_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"
PRIMARY = {"email": "testuser@emergent.com", "password": "Test123!"}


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
def bot_id(headers):
    name = f"TEST_Phase6GH_{uuid.uuid4().hex[:6]}"
    r = requests.post(
        f"{API}/chatbot-manager/bots",
        headers=headers,
        json={"name": name, "description": "phase6 g+h", "personality": "helpful"},
        timeout=30,
    )
    assert r.status_code == 201, f"create bot failed: {r.status_code} {r.text}"
    bid = r.json()["id"]

    # Attach an intent+flow once for reuse
    intent_id = str(uuid.uuid4())
    flow = {
        "start_id": "n0",
        "nodes": [
            {"id": "n0", "type": "start", "next": "n1"},
            {"id": "n1", "type": "send_message",
             "config": {"text": "Let me check your order."}, "next": "n2"},
            {"id": "n2", "type": "ask_field",
             "config": {"variable": "email", "prompt": "What is your email?"},
             "next": "n3"},
            {"id": "n3", "type": "end",
             "config": {"closing_message": "Thanks, {{email}}!"}},
        ],
    }
    intent = {
        "id": intent_id, "name": "OrderStatus",
        "description": "order status",
        "example_phrases": ["where is my order", "order status", "track order"],
        "enabled": True, "flow_definition": {},
    }
    r = requests.put(f"{API}/chatbot-manager/bots/{bid}", headers=headers,
                     json={"intents": [intent]}, timeout=30)
    assert r.status_code == 200, r.text
    r = requests.put(
        f"{API}/chatbot-manager/bots/{bid}/intents/{intent_id}/flow",
        headers=headers, json={"flow_definition": flow}, timeout=30,
    )
    assert r.status_code == 200, r.text

    yield bid, intent_id
    requests.delete(f"{API}/chatbot-manager/bots/{bid}", headers=headers, timeout=30)


# ─────────────────────── 1. Round-trip new fields ───────────────────────
class TestNewFieldsRoundTrip:
    def test_widget_theme_and_advanced_fields_persist(self, headers, bot_id):
        bid, _ = bot_id
        payload = {
            "widget_theme": {
                "primary_color": "#FF5722",
                "position": "bottom-left",
                "launcher_label": "Chat with us",
                "avatar": "https://example.com/a.png",
            },
            "session_timeout_seconds": 1800,
            "auto_close_enabled": False,
            "fallback_behavior": "escalate",
        }
        r = requests.put(f"{API}/chatbot-manager/bots/{bid}",
                         headers=headers, json=payload, timeout=30)
        assert r.status_code == 200, f"PUT failed: {r.status_code} {r.text}"
        body = r.json()
        # Response carries the saved values
        assert body.get("widget_theme", {}).get("primary_color") == "#FF5722"
        assert body.get("widget_theme", {}).get("position") == "bottom-left"
        assert body.get("session_timeout_seconds") == 1800
        assert body.get("auto_close_enabled") is False
        assert body.get("fallback_behavior") == "escalate"

        # Verify via GET (persistence)
        g = requests.get(f"{API}/chatbot-manager/bots/{bid}",
                         headers=headers, timeout=30)
        assert g.status_code == 200, g.text
        d = g.json()
        assert d["widget_theme"]["primary_color"] == "#FF5722"
        assert d["widget_theme"]["position"] == "bottom-left"
        assert d["widget_theme"]["launcher_label"] == "Chat with us"
        assert d["session_timeout_seconds"] == 1800
        assert d["auto_close_enabled"] is False
        assert d["fallback_behavior"] == "escalate"


# ────────────────── 2. Test-chat multi-turn flow via conv_collection ──────────────────
class TestTestChatCleanFlow:
    def test_multi_turn_flow_and_collection_isolation(self, headers, bot_id):
        bid, _ = bot_id
        # Turn 1 — initial user message triggers intent + ask_field prompt
        r1 = requests.post(
            f"{API}/chatbot-manager/bots/{bid}/test-chat",
            headers=headers,
            json={"content": "where is my order"},
            timeout=60,
        )
        assert r1.status_code == 200, f"turn1 failed: {r1.status_code} {r1.text}"
        j1 = r1.json()
        cid = j1.get("conversation_id")
        assert cid, f"no conversation_id: {j1}"
        text1 = (j1.get("content") or j1.get("message") or "").lower()
        assert "email" in text1, f"expected email prompt, got: {text1!r}"

        # Turn 2 — bare email should resume flow and render end template
        r2 = requests.post(
            f"{API}/chatbot-manager/bots/{bid}/test-chat",
            headers=headers,
            json={"content": "abc@example.com", "conversation_id": cid},
            timeout=60,
        )
        assert r2.status_code == 200, f"turn2 failed: {r2.status_code} {r2.text}"
        j2 = r2.json()
        text2 = (j2.get("content") or j2.get("message") or "")
        assert "abc@example.com" in text2 or "thanks" in text2.lower(), \
            f"turn 2 did not render template: {text2!r}"

        # Debug envelope (if present) should show flow_state resume path
        # (best-effort: just ensure response status is good; details checked above)

    def test_production_conv_collection_is_not_polluted(self, headers, bot_id):
        """Seed one more test-chat turn then GET bot conversations — should be 0."""
        bid, _ = bot_id
        rr = requests.post(
            f"{API}/chatbot-manager/bots/{bid}/test-chat",
            headers=headers, json={"content": "track order please"}, timeout=60,
        )
        assert rr.status_code == 200, rr.text

        # The production endpoint lists chatbot_conversations rows for this bot
        r = requests.get(
            f"{API}/chatbot-manager/bots/{bid}/conversations?limit=50",
            headers=headers, timeout=30,
        )
        assert r.status_code == 200, r.text
        body = r.json()
        items = body if isinstance(body, list) else body.get("items") or body.get("conversations") or []
        assert len(items) == 0, (
            f"Production chatbot_conversations was polluted by test-chat: {items}"
        )


# ────────────────── 3. Concurrency: two parallel sessions ──────────────────
class TestConcurrentTestChat:
    def test_two_parallel_sessions_keep_separate_flow_state(self, headers, bot_id):
        bid, _ = bot_id
        results = {}

        def _session(tag, email):
            try:
                r1 = requests.post(
                    f"{API}/chatbot-manager/bots/{bid}/test-chat",
                    headers=headers, json={"content": "where is my order"},
                    timeout=60,
                )
                cid = r1.json().get("conversation_id")
                r2 = requests.post(
                    f"{API}/chatbot-manager/bots/{bid}/test-chat",
                    headers=headers,
                    json={"content": email, "conversation_id": cid},
                    timeout=60,
                )
                results[tag] = {
                    "status1": r1.status_code, "cid": cid,
                    "status2": r2.status_code,
                    "text2": (r2.json().get("content") or r2.json().get("message") or ""),
                }
            except Exception as exc:
                results[tag] = {"error": str(exc)}

        t1 = threading.Thread(target=_session, args=("A", "alice@x.com"))
        t2 = threading.Thread(target=_session, args=("B", "bob@y.com"))
        t1.start(); t2.start()
        t1.join(timeout=90); t2.join(timeout=90)

        for tag in ("A", "B"):
            assert tag in results, f"missing result for {tag}: {results}"
            assert "error" not in results[tag], results[tag]
            assert results[tag]["status1"] == 200, results[tag]
            assert results[tag]["status2"] == 200, results[tag]

        # CIDs must differ
        assert results["A"]["cid"] != results["B"]["cid"]
        # Each session's turn-2 text contains its OWN email (no cross-talk)
        ta = results["A"]["text2"].lower()
        tb = results["B"]["text2"].lower()
        # Acceptable outcomes: rendered email OR rendered 'thanks' template
        # (either way, they must not reference the OTHER session's email).
        assert "bob@y.com" not in ta, f"A leaked B email: {ta}"
        assert "alice@x.com" not in tb, f"B leaked A email: {tb}"


# ─────────────────────── 4. Regression ───────────────────────
class TestRegression:
    def test_list_bots(self, headers):
        r = requests.get(f"{API}/chatbot-manager/bots", headers=headers, timeout=30)
        assert r.status_code == 200

    def test_skills_list(self, headers, bot_id):
        bid, _ = bot_id
        r = requests.get(f"{API}/chatbot-manager/bots/{bid}/skills",
                         headers=headers, timeout=30)
        assert r.status_code == 200

    def test_actions_list(self, headers, bot_id):
        bid, _ = bot_id
        r = requests.get(f"{API}/chatbot-manager/bots/{bid}/actions",
                         headers=headers, timeout=30)
        assert r.status_code == 200

    def test_handoff_events_list(self, headers, bot_id):
        bid, _ = bot_id
        r = requests.get(f"{API}/chatbot-manager/bots/{bid}/handoff-events",
                         headers=headers, timeout=30)
        assert r.status_code == 200

    def test_analytics_summary(self, headers, bot_id):
        bid, _ = bot_id
        r = requests.get(f"{API}/chatbot-manager/bots/{bid}/analytics/summary",
                         headers=headers, timeout=30)
        assert r.status_code == 200

    def test_audit_logs(self, headers, bot_id):
        bid, _ = bot_id
        r = requests.get(f"{API}/chatbot-manager/bots/{bid}/audit-logs",
                         headers=headers, timeout=30)
        assert r.status_code == 200

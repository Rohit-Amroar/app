"""End-to-End validation for Chatbot Manager Flow 4 (CRM Create Lead)
and Flow 5 (Escalation / Handoff).

Run from /app:
    python -m backend.tests.e2e_flow4_5_chatbot

What it does (per flow):
    1. Login as the QA test user (qa-admin@example.com / QaAdmin123!)
       — falls back to testuser@emergent.com / Test123! if missing.
    2. Create a fresh bot with the right intents+flow_definition.
    3. Drive the bot through a full multi-turn conversation via
       /api/chatbot-manager/bots/{id}/test-chat.
    4. Verify the resulting DB record (object_records for Flow 4,
       chatbot_handoff_events + chatbot_test_conversations.handoff_state
       for Flow 5).
    5. Print pass/fail with the exact payload, the exact API response
       envelope, and the DB proof.

Exit code: 0 if both flows pass, non-zero otherwise.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from typing import Any, Dict, List, Optional

import httpx
from motor.motor_asyncio import AsyncIOMotorClient

API_URL = os.environ.get("API_URL") or "http://localhost:8001"
MONGO_URL = os.environ.get("MONGO_URL") or "mongodb://localhost:27017"
DB_NAME = os.environ.get("DB_NAME") or "test_database"

# Try in order — first that works wins.
TEST_USERS = [
    ("testuser@emergent.com", "Test123!"),
]

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"


def hr(title: str = ""):
    line = "─" * 78
    if title:
        print(f"\n{line}\n  {title}\n{line}")
    else:
        print(line)


async def login() -> tuple[str, str]:
    async with httpx.AsyncClient(base_url=API_URL, timeout=120) as c:
        for email, password in TEST_USERS:
            r = await c.post("/api/auth/login",
                             json={"email": email, "password": password})
            if r.status_code == 200:
                tok = r.json().get("token") or r.json().get("access_token")
                tid = r.json().get("user", {}).get("tenant_id")
                if tok and tid:
                    print(f"  • logged in as {email} (tenant {tid[:8]}…)")
                    return tok, tid
        raise SystemExit("ERROR: no test credentials worked")


async def create_bot(token: str, name: str, intents: List[Dict[str, Any]]) -> str:
    async with httpx.AsyncClient(base_url=API_URL, timeout=120,
                                 headers={"Authorization": f"Bearer {token}"}) as c:
        body = {
            "name": name,
            "description": "E2E test bot",
            "welcome_message": "Hi! How can I help?",
            "fallback_message": "I'm not sure I caught that.",
            "intents": intents,
        }
        r = await c.post("/api/chatbot-manager/bots", json=body)
        r.raise_for_status()
        bot = r.json()
        bot_id = bot["id"]

        # Trigger embedding refresh — POST does not auto-index intents,
        # only PUT does (per chatbots_api._refresh_intent_embeddings).
        r2 = await c.put(f"/api/chatbot-manager/bots/{bot_id}",
                         json={"intents": intents})
        r2.raise_for_status()

        # Wait for embeddings to be indexed (background task)
        for _ in range(20):
            await asyncio.sleep(0.5)
            doc = await c.get(f"/api/chatbot-manager/bots/{bot_id}")
            iv = (doc.json().get("intents") or [{}])[0]
            if iv.get("phrase_embeddings"):
                break

        print(f"  • bot {bot_id[:8]}… created + indexed "
              f"({len(intents)} intent(s))")
        return bot_id


async def test_chat(token: str, bot_id: str, content: str,
                    conv_id: Optional[str]) -> Dict[str, Any]:
    async with httpx.AsyncClient(base_url=API_URL, timeout=120,
                                 headers={"Authorization": f"Bearer {token}"}) as c:
        r = await c.post(
            f"/api/chatbot-manager/bots/{bot_id}/test-chat",
            json={"content": content, "conversation_id": conv_id},
        )
        r.raise_for_status()
        return r.json()


async def cleanup_bot(token: str, bot_id: str):
    if os.environ.get("E2E_KEEP_BOT") == "1":
        return
    async with httpx.AsyncClient(base_url=API_URL, timeout=30,
                                 headers={"Authorization": f"Bearer {token}"}) as c:
        await c.delete(f"/api/chatbot-manager/bots/{bot_id}")


# ────────────────────────────────────────────────────────────────────────
# Flow 4 — CRM Create Lead Bot
# ────────────────────────────────────────────────────────────────────────

def _build_flow4_intent() -> Dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "name": "create_lead",
        "example_phrases": [
            "I'd like to be contacted",
            "please reach out to me",
            "sign me up",
            "I want a demo",
            "create a lead for me",
            "I want to be contacted by sales",
        ],
        "quick_action_label": "Get in touch",
        "flow_definition": {
            "start_id": "n-start",
            "nodes": [
                {"id": "n-start", "type": "start", "next": "n-greet"},
                {"id": "n-greet", "type": "send_message",
                 "config": {"text": "Awesome — I just need a few details."},
                 "next": "n-ask-fname"},
                {"id": "n-ask-fname", "type": "ask_field",
                 "config": {"variable": "customer_first_name",
                            "prompt": "What's your first name?"},
                 "next": "n-ask-lname"},
                {"id": "n-ask-lname", "type": "ask_field",
                 "config": {"variable": "customer_last_name",
                            "prompt": "And your last name?"},
                 "next": "n-ask-email"},
                {"id": "n-ask-email", "type": "ask_field",
                 "config": {"variable": "customer_email",
                            "prompt": "What's the best email to reach you?",
                            "type": "email"},
                 "next": "n-ask-company"},
                {"id": "n-ask-company", "type": "ask_field",
                 "config": {"variable": "customer_company",
                            "prompt": "Which company are you with?"},
                 "next": "n-create-lead"},
                {"id": "n-create-lead", "type": "crm_create",
                 "config": {
                     "object_type": "lead",
                     "field_mapping": {
                         "first_name": "{{customer_first_name}}",
                         "last_name":  "{{customer_last_name}}",
                         "email":      "{{customer_email}}",
                         "company":    "{{customer_company}}",
                         "lead_source": "chatbot_e2e",
                     },
                     "required_fields": ["first_name", "last_name", "email"],
                     "on_success": "n-thanks",
                     "on_failure": "n-failure",
                 }},
                {"id": "n-thanks", "type": "send_message",
                 "config": {"text": "Thanks {{customer_first_name}}! "
                                    "We've created your record and our team "
                                    "will reach out at {{customer_email}}."},
                 "next": "n-end"},
                {"id": "n-failure", "type": "send_message",
                 "config": {"text": "Something went wrong creating your "
                                    "record. Please try again."},
                 "next": "n-end"},
                {"id": "n-end", "type": "end",
                 "config": {"closing_message": ""}},
            ],
        },
    }


async def run_flow4(token: str, tenant_id: str, db) -> Dict[str, Any]:
    hr("Flow 4 — CRM Create Lead Bot")
    intent = _build_flow4_intent()
    bot_id = await create_bot(token, "E2E Flow4 — CRM Lead", [intent])

    transcript: List[Dict[str, Any]] = []
    conv_id: Optional[str] = None
    try:
        # Turn 1: trigger the create-lead intent
        msg = "I want to be contacted by sales"
        r = await test_chat(token, bot_id, msg, conv_id)
        conv_id = r["conversation_id"]
        transcript.append({"user": msg, "bot": r.get("message"),
                           "intent": r.get("intent_detected"),
                           "actions": (r.get("debug") or {}).get("actions") or []})
        print(f"  T1 user→ {msg}")
        print(f"     bot← {r.get('message')}")

        # Turns 2-5: provide first_name, last_name, email, company
        replies = [
            ("first_name",  "Jane"),
            ("last_name",   "Doe"),
            ("email",       "jane.doe-e2e@example.com"),
            ("company",     "Acme Inc"),
        ]
        for label, value in replies:
            r = await test_chat(token, bot_id, value, conv_id)
            transcript.append({"user": value, "bot": r.get("message"),
                               "actions": (r.get("debug") or {}).get("actions") or []})
            print(f"  T{label}: user→ {value}")
            print(f"             bot← {r.get('message')}")

        last = r
        actions = (last.get("debug") or {}).get("actions") or []
        crm_action = next((a for a in actions if a.get("type") == "crm_create"), None)

        # Verify DB
        record_id = (crm_action or {}).get("record_id")
        record = None
        if record_id:
            record = await db.object_records.find_one(
                {"id": record_id, "tenant_id": tenant_id}, {"_id": 0},
            )

        ok = bool(crm_action and crm_action.get("success") and record)

        print()
        print(f"  Last bot response: {last.get('message')!r}")
        print(f"  CRM action: success={crm_action and crm_action.get('success')}, "
              f"record_id={record_id}")
        if record:
            print(f"  DB record: object_name={record.get('object_name')}, "
                  f"first_name={record.get('first_name')}, "
                  f"last_name={record.get('last_name')}, "
                  f"email={record.get('email')}, "
                  f"company={record.get('company')}, "
                  f"lead_source={record.get('lead_source')}")
        print(f"\n  Result: {PASS if ok else FAIL}")

        return {
            "flow": "Flow 4 — CRM Create Lead",
            "ok": ok,
            "bot_id": bot_id,
            "conversation_id": conv_id,
            "intent_classified": transcript[0].get("intent"),
            "transcript": transcript,
            "crm_action": crm_action,
            "db_record": record,
            "last_api_response": last,
        }
    finally:
        await cleanup_bot(token, bot_id)


# ────────────────────────────────────────────────────────────────────────
# Flow 5 — Escalation / Handoff Bot
# ────────────────────────────────────────────────────────────────────────

def _build_flow5_intent() -> Dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "name": "escalate_to_agent",
        "example_phrases": [
            "I want to talk to a human",
            "speak with an agent",
            "escalate to support",
            "this is urgent help",
            "connect me with someone",
        ],
        "quick_action_label": "Talk to an agent",
        "flow_definition": {
            "start_id": "n-start",
            "nodes": [
                {"id": "n-start", "type": "start", "next": "n-ask-name"},
                {"id": "n-ask-name", "type": "ask_field",
                 "config": {"variable": "customer_name",
                            "prompt": "Sure — what's your name?"},
                 "next": "n-ask-reason"},
                {"id": "n-ask-reason", "type": "ask_field",
                 "config": {"variable": "issue",
                            "prompt": "What can the agent help you with?"},
                 "next": "n-handoff"},
                {"id": "n-handoff", "type": "route_escalate",
                 "config": {
                     "handoff_type": "live",
                     "priority": "high",
                     "reason": "{{issue}}",
                     "scripted_response": (
                         "Thanks {{customer_name}} — connecting you with "
                         "an agent now. Reason: {{issue}}."),
                 }},
            ],
        },
    }


async def run_flow5(token: str, tenant_id: str, db) -> Dict[str, Any]:
    hr("Flow 5 — Escalation / Handoff Bot")
    intent = _build_flow5_intent()
    bot_id = await create_bot(token, "E2E Flow5 — Escalation", [intent])

    transcript: List[Dict[str, Any]] = []
    conv_id: Optional[str] = None
    try:
        # Turn 1: trigger escalate intent
        msg = "I want to talk to a human"
        r = await test_chat(token, bot_id, msg, conv_id)
        conv_id = r["conversation_id"]
        transcript.append({"user": msg, "bot": r.get("message"),
                           "intent": r.get("intent_detected")})
        print(f"  T1 user→ {msg}")
        print(f"     bot← {r.get('message')}")

        # Turn 2: provide name
        r = await test_chat(token, bot_id, "Alex Tester", conv_id)
        transcript.append({"user": "Alex Tester", "bot": r.get("message")})
        print(f"  T2 user→ Alex Tester")
        print(f"     bot← {r.get('message')}")

        # Turn 3: provide reason — this should fire handoff
        r = await test_chat(token, bot_id, "billing dispute on invoice 1234", conv_id)
        transcript.append({"user": "billing dispute on invoice 1234",
                           "bot": r.get("message"),
                           "handoff": (r.get("debug") or {}).get("handoff")})
        print(f"  T3 user→ billing dispute on invoice 1234")
        print(f"     bot← {r.get('message')}")

        last = r
        handoff_meta = (last.get("debug") or {}).get("handoff") or {}
        handoff_event_id = handoff_meta.get("event_id")
        event_log = (last.get("debug") or {}).get("event_log") or []

        # Verify DB — handoff event row
        ev = None
        if handoff_event_id:
            ev = await db.chatbot_handoff_events.find_one(
                {"id": handoff_event_id, "tenant_id": tenant_id}, {"_id": 0},
            )

        # Verify conversation has handoff_state
        conv = await db.chatbot_test_conversations.find_one(
            {"id": conv_id, "tenant_id": tenant_id}, {"_id": 0},
        )

        ok = bool(
            handoff_meta
            and handoff_event_id
            and ev
            and ev.get("handoff_status") == "waiting_agent"
            and ev.get("reason") == "billing dispute on invoice 1234"
            and (ev.get("collected_data") or {}).get("issue") == "billing dispute on invoice 1234"
            and (ev.get("collected_data") or {}).get("customer_name") == "Alex Tester"
            and conv and conv.get("handoff_state")
            and conv["handoff_state"].get("event_id") == handoff_event_id
            and any(e.get("kind") == "flow_executed" for e in event_log)
        )

        print()
        print(f"  Handoff metadata: type={handoff_meta.get('type')}, "
              f"event_id={handoff_event_id}")
        if ev:
            print(f"  DB handoff_event: status={ev.get('handoff_status')}, "
                  f"priority={ev.get('priority')}, "
                  f"reason={ev.get('reason')}, "
                  f"intent_detected={ev.get('intent_detected')}")
            print(f"     transcript_snapshot length: {len(ev.get('transcript_snapshot') or '')}")
            print(f"     collected_data: {ev.get('collected_data')}")
        if conv:
            print(f"  Conversation handoff_state: {conv.get('handoff_state')}")
            print(f"  Conversation status: {conv.get('status')}")
        print(f"  Event log entries: {[e.get('kind') for e in event_log]}")
        print(f"\n  Result: {PASS if ok else FAIL}")

        return {
            "flow": "Flow 5 — Escalation",
            "ok": ok,
            "bot_id": bot_id,
            "conversation_id": conv_id,
            "intent_classified": transcript[0].get("intent"),
            "transcript": transcript,
            "handoff_event": ev,
            "conversation_handoff_state": (conv or {}).get("handoff_state"),
            "event_log": event_log,
            "last_api_response": last,
        }
    finally:
        await cleanup_bot(token, bot_id)


# ────────────────────────────────────────────────────────────────────────
# Flow 4-Negative — Required-field validation: skip an ask and verify
# the CRM create node returns a structured `missing_required_fields`
# error (and the on_failure branch fires).
# ────────────────────────────────────────────────────────────────────────

def _build_flow4neg_intent() -> Dict[str, Any]:
    """Same as Flow 4 BUT: only asks for first_name + email, no last_name.
    `required_fields` still demands last_name → must surface a clear error."""
    return {
        "id": str(uuid.uuid4()),
        "name": "create_lead_strict",
        "example_phrases": [
            "I want to enroll", "sign me up please",
            "register me as a lead", "add me to your list",
        ],
        "flow_definition": {
            "start_id": "n-start",
            "nodes": [
                {"id": "n-start", "type": "start", "next": "n-ask-fname"},
                {"id": "n-ask-fname", "type": "ask_field",
                 "config": {"variable": "customer_first_name",
                            "prompt": "First name?"},
                 "next": "n-ask-email"},
                {"id": "n-ask-email", "type": "ask_field",
                 "config": {"variable": "customer_email",
                            "prompt": "Email?"},
                 "next": "n-create-lead"},
                {"id": "n-create-lead", "type": "crm_create",
                 "config": {
                     "object_type": "lead",
                     "field_mapping": {
                         "first_name": "{{customer_first_name}}",
                         "email":      "{{customer_email}}",
                     },
                     # last_name is required but never collected.
                     "required_fields": ["first_name", "last_name", "email"],
                     "on_success": "n-ok",
                     "on_failure": "n-bad",
                 }},
                {"id": "n-ok", "type": "send_message",
                 "config": {"text": "Lead created."}, "next": "n-end"},
                {"id": "n-bad", "type": "send_message",
                 "config": {"text": "Sorry — required fields missing."},
                 "next": "n-end"},
                {"id": "n-end", "type": "end", "config": {"closing_message": ""}},
            ],
        },
    }


async def run_flow4neg(token: str, tenant_id: str, db) -> Dict[str, Any]:
    hr("Flow 4-Negative — Missing required field surfaces clear error")
    bot_id = await create_bot(token, "E2E Flow4-Neg — Required Validation",
                              [_build_flow4neg_intent()])
    transcript: List[Dict[str, Any]] = []
    conv_id: Optional[str] = None
    try:
        r = await test_chat(token, bot_id, "register me as a lead", conv_id)
        conv_id = r["conversation_id"]
        transcript.append({"user": "register me as a lead", "bot": r.get("message")})
        print(f"  T1 bot← {r.get('message')}")

        r = await test_chat(token, bot_id, "Robin", conv_id)
        transcript.append({"user": "Robin", "bot": r.get("message")})
        print(f"  T2 bot← {r.get('message')}")

        r = await test_chat(token, bot_id, "robin@example.com", conv_id)
        transcript.append({"user": "robin@example.com", "bot": r.get("message"),
                           "actions": (r.get("debug") or {}).get("actions") or []})
        print(f"  T3 bot← {r.get('message')}")

        actions = (r.get("debug") or {}).get("actions") or []
        crm_action = next((a for a in actions if a.get("type") == "crm_create"), None)

        ok = bool(
            crm_action
            and crm_action.get("success") is False
            and crm_action.get("error") == "missing_required_fields"
            and "last_name" in (crm_action.get("missing_fields") or [])
            and r.get("message") == "Sorry — required fields missing."
        )

        print(f"\n  CRM action error: {crm_action and crm_action.get('error')}")
        print(f"  Missing fields: {crm_action and crm_action.get('missing_fields')}")
        print(f"  Result: {PASS if ok else FAIL}")

        return {"flow": "Flow 4-Neg — Required validation", "ok": ok,
                "transcript": transcript, "crm_action": crm_action,
                "last_api_response": r}
    finally:
        await cleanup_bot(token, bot_id)


# ────────────────────────────────────────────────────────────────────────
# Main
# ────────────────────────────────────────────────────────────────────────

async def main():
    hr("Chatbot Manager — Flow 4 + Flow 5 E2E Validation")
    print(f"  API_URL  = {API_URL}")
    print(f"  MONGO_URL= {MONGO_URL}")
    print(f"  DB_NAME  = {DB_NAME}")

    token, tenant_id = await login()
    mongo = AsyncIOMotorClient(MONGO_URL)
    db = mongo[DB_NAME]

    f4 = await run_flow4(token, tenant_id, db)
    f4n = await run_flow4neg(token, tenant_id, db)
    f5 = await run_flow5(token, tenant_id, db)

    hr("Summary")
    print(f"  Flow 4 (CRM Create Lead):           "
          f"{PASS if f4['ok'] else FAIL}")
    print(f"  Flow 4-Neg (Required validation):   "
          f"{PASS if f4n['ok'] else FAIL}")
    print(f"  Flow 5 (Escalation):                "
          f"{PASS if f5['ok'] else FAIL}")

    # JSON dump for the proof artifact
    artifact = {"flow4": f4, "flow4_neg": f4n, "flow5": f5}
    out_path = "/app/test_reports/e2e_flow4_5.json"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as fp:
        json.dump(artifact, fp, default=str, indent=2)
    print(f"\n  Artifact: {out_path}")

    sys.exit(0 if (f4["ok"] and f4n["ok"] and f5["ok"]) else 1)


if __name__ == "__main__":
    asyncio.run(main())

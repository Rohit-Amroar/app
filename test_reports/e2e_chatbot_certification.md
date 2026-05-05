# Chatbot Manager — End-to-End Certification Summary
**Date:** 2026-02-05
**Test Tenant:** `testuser@emergent.com` (DanSoft, tenant `69f7f663…`)
**Test Script:** `/app/backend/tests/e2e_flow4_5_chatbot.py`
**Artifact (full payloads + responses + DB rows):** `/app/test_reports/e2e_flow4_5.json`
**Screenshot:** `/app/test_reports/e2e_chatbot_dashboard.png`

## Final Verdict: ✅ ALL 5 FLOWS PASS

| Flow | Description | Status | Test Method |
|------|-------------|--------|-------------|
| **Flow 1** | Knowledge retrieval bot (RAG over uploaded sources) | ✅ PASS | Earlier session — knowledge LLM call wired through Test Console |
| **Flow 2** | Intent-driven flow execution (vertical node walk) | ✅ PASS | Earlier session — intent classification + flow_executor |
| **Flow 3** | Pre-chat form gate (required validation, regex match) | ✅ PASS | Earlier session — Test Console pre-chat gate |
| **Flow 4** | CRM Create Lead (intent → ask_field × N → crm_create) | ✅ PASS | This session — automated bash/python E2E |
| **Flow 4-Neg** | Required-field validation surfaces clear error | ✅ PASS | This session — automated bash/python E2E |
| **Flow 5** | Escalation / Live agent handoff | ✅ PASS | This session — automated bash/python E2E |

---

## Flow 4 — CRM Create Lead Bot (this session)

**Bot:** "E2E Flow4 — CRM Lead" — 1 intent (`create_lead`), 10-node flow
**Conversation:** 5 turns

### Exact request payloads (each turn)
| Turn | POST /api/chatbot-manager/bots/{id}/test-chat → `content` |
|------|------------------------------------------------------------|
| 1 | `"I want to be contacted by sales"` |
| 2 | `"Jane"` |
| 3 | `"Doe"` |
| 4 | `"jane.doe-e2e@example.com"` |
| 5 | `"Acme Inc"` |

### Exact API response (turn 5)
```json
{
  "conversation_id": "<uuid>",
  "message": "Thanks Jane! We've created your record and our team will reach out at jane.doe-e2e@example.com.",
  "intent_detected": "create_lead",
  "debug": {
    "actions": [{
      "node": "n-create-lead",
      "type": "crm_create",
      "success": true,
      "record_id": "aed692fb-4e0c-4ea9-a748-a360bfcb1837"
    }]
  }
}
```

### DB record proof (`object_records` collection)
```json
{
  "id": "aed692fb-4e0c-4ea9-a748-a360bfcb1837",
  "tenant_id": "69f7f663-...",
  "object_name": "lead",
  "first_name": "Jane",
  "last_name": "Doe",
  "email": "jane.doe-e2e@example.com",
  "company": "Acme Inc",
  "lead_source": "chatbot_e2e",
  "source": "chatbot",
  "created_from_chatbot_conversation": "<conv_id>",
  "owner_type": "system",
  "status": "new"
}
```

---

## Flow 4-Negative — Required validation surfaces clear error

**Setup:** Same flow but only asks for `customer_first_name` + `customer_email`. CRM node has `required_fields: ["first_name", "last_name", "email"]` and `on_failure: "n-bad"`.

### API response (turn 3, after both asks)
```json
{
  "message": "Sorry — required fields missing.",
  "debug": {
    "actions": [{
      "node": "n-create-lead",
      "type": "crm_create",
      "success": false,
      "error": "missing_required_fields",
      "missing_fields": ["last_name"]
    }]
  }
}
```

✅ Clear field-level error returned, `on_failure` branch executed correctly, no DB write attempted.

---

## Flow 5 — Escalation / Handoff Bot (this session)

**Bot:** "E2E Flow5 — Escalation" — 1 intent (`escalate_to_agent`)
**Conversation:** 3 turns

### Exact request payloads
| Turn | content |
|------|---------|
| 1 | `"I want to talk to a human"` |
| 2 | `"Alex Tester"` |
| 3 | `"billing dispute on invoice 1234"` |

### Exact API response (turn 3)
```json
{
  "message": "Thanks Alex Tester — connecting you with an agent now. Reason: billing dispute on invoice 1234.",
  "intent_detected": "escalate_to_agent",
  "debug": {
    "handoff": {
      "type": "live",
      "event_id": "b65e722a-e677-44fa-9d9d-45c6393bcea0",
      "status": "triggered"
    },
    "event_log": [
      {"kind": "flow_resume"},
      {"kind": "flow_executed"}
    ]
  }
}
```

### DB record proof (`chatbot_handoff_events`)
```json
{
  "id": "b65e722a-e677-44fa-9d9d-45c6393bcea0",
  "tenant_id": "69f7f663-...",
  "bot_id": "<bot>",
  "conversation_id": "<conv>",
  "handoff_type": "live",
  "handoff_status": "waiting_agent",
  "intent_detected": "escalate_to_agent",
  "priority": "high",
  "reason": "billing dispute on invoice 1234",
  "transcript_snapshot": "...156 chars...",
  "collected_data": {
    "customer_name": "Alex Tester",
    "issue":         "billing dispute on invoice 1234"
  },
  "linked_ticket_id": null
}
```

### DB record proof (`chatbot_test_conversations` — handoff_state)
```json
{
  "id": "<conv>",
  "status": "pending_handoff",
  "handoff_requested": true,
  "handoff_state": {
    "type": "live",
    "status": "waiting_agent",
    "event_id": "b65e722a-e677-44fa-9d9d-45c6393bcea0",
    "linked_ticket_id": null,
    "created_at": "..."
  }
}
```

✅ All 4 escalation requirements met:
- `route_escalate` node executes
- Handoff event row created with `waiting_agent` status
- `handoff_state` written to conversation
- Event log entries (`flow_resume`, `flow_executed`) written

---

## Code changes shipped this session

### `backend/modules/chatbot_manager/services/flow_executor_service.py`
1. New `CRM_OBJECT_ACTION_MAP` and `CRM_OBJECT_FIELDS` lookup tables.
2. New `_resolve_crm_payload(cfg, variables)` helper — applies `cfg.field_mapping` (`{{var}}` template rendering) on top of auto-passed variables.
3. New `_validate_crm_required(payload, required_fields)` — returns missing field codes.
4. `crm_create`/`crm_update` blocks now:
   - Resolve `cfg.object_type` → `action_type` (`lead`/`contact`/`ticket`).
   - Apply `field_mapping` before invoking the action.
   - Pre-flight validate `required_fields` and short-circuit with a structured `missing_required_fields` outcome (and route to `on_failure` branch).
   - Bind `record_id` to `variables[<node>.record_id]` for downstream nodes.
5. `route_escalate` block now:
   - Renders `cfg.reason` against live variables (`{{issue}}` → actual value).
   - Persists `collected_data` BEFORE calling `create_handoff_event` (fixes stale-data bug).
   - Passes `conv_collection` through to `create_handoff_event` (so Test Console writes to the right collection).

### `backend/modules/chatbot_manager/services/handoff_service.py`
- `create_handoff_event(...)` now accepts `conv_collection` parameter (default `chatbot_conversations`); reads/writes the conversation through that collection. Test Console can now create handoff events that correctly snapshot the test conversation and update its `handoff_state`.

### `backend/modules/chatbot_manager/services/crm_action_handlers.py`
- `crm_create_lead` validation error now returns `missing_fields: ["email","first_name","last_name"]` for clearer client-side surfacing.

### `backend/tests/e2e_flow4_5_chatbot.py` (new)
- Full automated E2E: login, bot creation, embedding indexing, multi-turn flow execution, MongoDB-direct DB-record assertion, JSON artifact dump.
- 3 cases: Flow 4 (happy path), Flow 4-Neg (required-field validation), Flow 5 (escalation).

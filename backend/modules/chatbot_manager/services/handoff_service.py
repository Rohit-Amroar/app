"""
Phase 4 — Real handoff workflow (internal-only, no Slack/Teams yet).

Creates a row in `chatbot_handoff_events` whenever an `escalate` intent
fires (or the runtime detects another reason to hand off). The bot
agent UI (a future build) will read this collection.

Three handoff types supported:
  * live      — status=waiting_agent (immediate)
  * deferred  — status=queued (offline; agent picks up later)
  * ticket    — also creates a CRM ticket and links it
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

HANDOFF_COLLECTION = "chatbot_handoff_events"

LIVE = "live"
DEFERRED = "deferred"
TICKET = "ticket"

STATUS_WAITING = "waiting_agent"
STATUS_QUEUED = "queued"
STATUS_TICKETED = "ticketed"
STATUS_RESOLVED = "resolved"
STATUS_ABANDONED = "abandoned"


def _transcript_snapshot(messages: Optional[list]) -> str:
    if not messages:
        return ""
    lines = []
    for m in messages[-30:]:
        role = "User" if m.get("role") == "user" else "Bot"
        lines.append(f"{role}: {m.get('content', '')}")
    return "\n".join(lines)


async def create_handoff_event(
    db,
    *,
    tenant_id: str,
    bot_id: str,
    conversation_id: str,
    handoff_type: str = LIVE,
    intent_detected: Optional[str] = None,
    priority: str = "normal",
    reason: Optional[str] = None,
    conv_collection: str = "chatbot_conversations",
) -> Dict[str, Any]:
    """Snapshot the conversation and write a handoff event.

    Side-effects on the conversation:
      * status                   = pending_handoff
      * handoff_state            = {type, status, event_id, created_at}
      * handoff_requested        = True (legacy back-compat)

    For type='ticket' we additionally create a CRM ticket in `object_records`
    and link `linked_ticket_id` on the handoff event + conversation.

    `conv_collection` lets callers (e.g. Test Console) target the test
    conversations collection instead of the production one.
    """
    now = datetime.now(timezone.utc)

    conv = await db[conv_collection].find_one(
        {"id": conversation_id, "tenant_id": tenant_id},
        {"_id": 0, "messages": 1, "collected_data": 1, "user_identifier": 1},
    ) or {}

    transcript = _transcript_snapshot(conv.get("messages"))
    collected = conv.get("collected_data") or {}

    if handoff_type == LIVE:
        status_value = STATUS_WAITING
    elif handoff_type == DEFERRED:
        status_value = STATUS_QUEUED
    elif handoff_type == TICKET:
        status_value = STATUS_TICKETED
    else:
        status_value = STATUS_QUEUED

    event_id = str(uuid.uuid4())
    linked_ticket_id: Optional[str] = None

    # Ticket fallback path — also creates a CRM ticket
    if handoff_type == TICKET:
        from .crm_action_handlers import crm_create_ticket
        ticket_payload = {
            "subject": (reason or f"Chatbot handoff — {intent_detected or 'escalation'}")[:200],
            "description": transcript or "Customer requested handoff via chatbot.",
            "priority": priority,
            "requester_email": collected.get("email"),
            "requester_name": (
                f"{collected.get('first_name','').strip()} "
                f"{collected.get('last_name','').strip()}"
            ).strip() or collected.get("name"),
        }
        ticket_result = await crm_create_ticket(
            db, tenant_id=tenant_id, payload=ticket_payload,
            conversation_id=conversation_id,
        )
        if ticket_result.get("success"):
            linked_ticket_id = ticket_result.get("record_id")

    event = {
        "id": event_id,
        "tenant_id": tenant_id,
        "bot_id": bot_id,
        "conversation_id": conversation_id,
        "handoff_type": handoff_type,
        "handoff_status": status_value,
        "intent_detected": intent_detected,
        "transcript_snapshot": transcript,
        "collected_data": collected,
        "priority": priority,
        "reason": reason,
        "linked_ticket_id": linked_ticket_id,
        "assigned_agent_id": None,
        "resolved_at": None,
        "created_at": now,
        "updated_at": now,
    }
    await db[HANDOFF_COLLECTION].insert_one(event)

    await db[conv_collection].update_one(
        {"id": conversation_id, "tenant_id": tenant_id},
        {"$set": {
            "status": "pending_handoff",
            "handoff_requested": True,
            "handoff_state": {
                "type": handoff_type,
                "status": status_value,
                "event_id": event_id,
                "linked_ticket_id": linked_ticket_id,
                "created_at": now,
            },
        }},
    )

    event.pop("_id", None)
    return event


async def resolve_handoff(
    db, *, tenant_id: str, event_id: str, agent_id: Optional[str] = None,
    resolution_status: str = STATUS_RESOLVED,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    res = await db[HANDOFF_COLLECTION].update_one(
        {"id": event_id, "tenant_id": tenant_id},
        {"$set": {
            "handoff_status": resolution_status,
            "assigned_agent_id": agent_id,
            "resolved_at": now if resolution_status in (STATUS_RESOLVED, STATUS_ABANDONED) else None,
            "updated_at": now,
        }},
    )
    if res.matched_count == 0:
        return {"success": False, "error": "handoff_event_not_found"}
    event = await db[HANDOFF_COLLECTION].find_one({"id": event_id}, {"_id": 0})
    # Mirror status onto the conversation
    if event:
        await db.chatbot_conversations.update_one(
            {"id": event["conversation_id"], "tenant_id": tenant_id},
            {"$set": {
                "handoff_state.status": resolution_status,
                "status": "resolved" if resolution_status == STATUS_RESOLVED else "active",
            }},
        )
    return {"success": True, "event": event}

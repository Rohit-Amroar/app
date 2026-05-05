"""
Phase 4 — Internal CRM action handlers.

Reuses the existing `object_records` collection used by the CRM module.
Each action writes a row with the right `object_name` (lead/contact/case/etc.)
and is strictly tenant-scoped.

Field allow-lists prevent the chatbot from leaking unintended fields
(critical for GDPR-style guarantees the audit flagged earlier).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────────────────
# Allow-lists per action — chatbot can only write these fields, anything
# else is silently dropped before the insert/update.
# ────────────────────────────────────────────────────────────────────────

LEAD_FIELDS = {
    "first_name", "last_name", "email", "phone", "company", "job_title",
    "industry", "lead_source", "status", "city", "country", "state",
    "postal_code", "website", "description", "notes",
}

CONTACT_FIELDS = {
    "first_name", "last_name", "email", "phone", "job_title",
    "city", "country", "notes",
}

TICKET_FIELDS = {
    "subject", "description", "priority", "status", "category",
    "requester_email", "requester_name",
}


def _filter(payload: Dict[str, Any], allowlist: set) -> Dict[str, Any]:
    """Drop keys not in allowlist; coerce primitives to safe representations."""
    out: Dict[str, Any] = {}
    for k, v in (payload or {}).items():
        if k in allowlist and v is not None:
            out[k] = v if isinstance(v, (str, int, float, bool)) else str(v)
    return out


# ────────────────────────────────────────────────────────────────────────
# Concrete handlers
# ────────────────────────────────────────────────────────────────────────

async def crm_create_lead(
    db, *, tenant_id: str, payload: Dict[str, Any], conversation_id: Optional[str],
) -> Dict[str, Any]:
    fields = _filter(payload, LEAD_FIELDS)
    if not fields.get("email") and not (fields.get("first_name") or fields.get("last_name")):
        return {
            "success": False, "status": 400,
            "error": "missing_identity_fields",
            "missing_fields": ["email", "first_name", "last_name"],
            "summary": (
                "Lead must include at least one identity field "
                "(email, first_name, or last_name). None of these were "
                "supplied or all were dropped by the field allow-list."
            ),
        }
    now = datetime.now(timezone.utc)
    record = {
        "id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "object_name": "lead",
        "source": "chatbot",
        "lead_source": fields.get("lead_source") or "chatbot",
        "status": fields.get("status") or "new",
        "created_at": now,
        "updated_at": now,
        "owner_type": "system",
        "created_from_chatbot_conversation": conversation_id,
        **fields,
    }
    await db.object_records.insert_one(record)
    record.pop("_id", None)  # mongo mutates input
    return {
        "success": True, "status": 201,
        "record_id": record["id"],
        "summary": f"Created lead {record['id']}",
        "record": {k: record.get(k) for k in ("id", "first_name", "last_name", "email")},
    }


async def crm_update_lead(
    db, *, tenant_id: str, payload: Dict[str, Any], conversation_id: Optional[str],
) -> Dict[str, Any]:
    lead_id = payload.get("lead_id") or payload.get("record_id") or payload.get("id")
    if not lead_id:
        return {"success": False, "status": 400, "error": "lead_id_required",
                "summary": "Cannot update lead without lead_id."}
    fields = _filter(payload, LEAD_FIELDS)
    if not fields:
        return {"success": False, "status": 400, "error": "no_writable_fields",
                "summary": "No allowed fields supplied to update."}
    fields["updated_at"] = datetime.now(timezone.utc)
    res = await db.object_records.update_one(
        {"id": lead_id, "tenant_id": tenant_id, "object_name": "lead"},
        {"$set": fields},
    )
    if res.matched_count == 0:
        return {"success": False, "status": 404, "error": "lead_not_found",
                "summary": f"No lead {lead_id} for this tenant."}
    return {"success": True, "status": 200, "record_id": lead_id,
            "summary": f"Updated lead {lead_id}", "fields_updated": list(fields.keys())}


async def crm_create_contact(
    db, *, tenant_id: str, payload: Dict[str, Any], conversation_id: Optional[str],
) -> Dict[str, Any]:
    fields = _filter(payload, CONTACT_FIELDS)
    if not fields.get("email") and not (fields.get("first_name") or fields.get("last_name")):
        return {"success": False, "status": 400, "error": "missing_identity_fields",
                "summary": "Contact must include at least an email or a name."}
    now = datetime.now(timezone.utc)
    record = {
        "id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "object_name": "contact",
        "source": "chatbot",
        "created_at": now, "updated_at": now,
        "owner_type": "system",
        "created_from_chatbot_conversation": conversation_id,
        **fields,
    }
    await db.object_records.insert_one(record)
    record.pop("_id", None)
    return {"success": True, "status": 201, "record_id": record["id"],
            "summary": f"Created contact {record['id']}",
            "record": {k: record.get(k) for k in ("id", "first_name", "last_name", "email")}}


async def crm_create_ticket(
    db, *, tenant_id: str, payload: Dict[str, Any], conversation_id: Optional[str],
) -> Dict[str, Any]:
    fields = _filter(payload, TICKET_FIELDS)
    if not fields.get("subject") and not fields.get("description"):
        return {"success": False, "status": 400, "error": "missing_subject_or_description",
                "summary": "Ticket must include a subject or description."}
    now = datetime.now(timezone.utc)
    record = {
        "id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "object_name": "ticket",
        "source": "chatbot",
        "priority": fields.get("priority") or "normal",
        "status": fields.get("status") or "open",
        "created_at": now, "updated_at": now,
        "owner_type": "system",
        "created_from_chatbot_conversation": conversation_id,
        **fields,
    }
    await db.object_records.insert_one(record)
    record.pop("_id", None)
    return {"success": True, "status": 201, "record_id": record["id"],
            "summary": f"Created ticket {record['id']}",
            "record": {k: record.get(k) for k in ("id", "subject", "priority", "status")}}


async def crm_append_transcript(
    db, *, tenant_id: str, payload: Dict[str, Any], conversation_id: Optional[str],
) -> Dict[str, Any]:
    """Append a chat transcript to an existing CRM record's notes."""
    record_id = (
        payload.get("record_id") or payload.get("lead_id")
        or payload.get("contact_id") or payload.get("ticket_id")
    )
    if not record_id:
        return {"success": False, "status": 400, "error": "record_id_required",
                "summary": "Cannot append transcript without record_id."}
    transcript = payload.get("transcript")
    if not transcript and conversation_id:
        # Pull the conversation's messages for the transcript
        conv = await db.chatbot_conversations.find_one(
            {"id": conversation_id, "tenant_id": tenant_id},
            {"_id": 0, "messages": 1},
        )
        if conv:
            lines: List[str] = []
            for m in (conv.get("messages") or [])[-30:]:
                role = "User" if m.get("role") == "user" else "Bot"
                lines.append(f"{role}: {m.get('content', '')}")
            transcript = "\n".join(lines)
    if not transcript:
        return {"success": False, "status": 400, "error": "no_transcript",
                "summary": "No transcript content to append."}
    stamp = datetime.now(timezone.utc).isoformat()
    res = await db.object_records.update_one(
        {"id": record_id, "tenant_id": tenant_id},
        {"$set": {"updated_at": datetime.now(timezone.utc)},
         "$push": {"chatbot_transcripts": {"appended_at": stamp, "content": transcript}}},
    )
    if res.matched_count == 0:
        return {"success": False, "status": 404, "error": "record_not_found",
                "summary": f"No record {record_id} for this tenant."}
    return {"success": True, "status": 200, "record_id": record_id,
            "summary": f"Transcript appended to record {record_id}",
            "chars": len(transcript)}


# Dispatcher table — used by action_executor_service
CRM_HANDLERS = {
    "create_lead":       crm_create_lead,
    "update_lead":       crm_update_lead,
    "create_contact":    crm_create_contact,
    "create_ticket":     crm_create_ticket,
    "append_transcript": crm_append_transcript,
}

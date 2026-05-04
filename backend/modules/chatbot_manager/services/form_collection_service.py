"""
Phase 4 — Multi-turn form collection skill.

Stateful slot filling. State lives on the conversation document so it
survives reload + load-balanced pods.

Skill config shape:
    {
      "fields": [
        {"key": "name",   "label": "your name",    "required": true,
         "type": "text"},
        {"key": "email",  "label": "email",         "required": true,
         "type": "email"},
        {"key": "phone",  "label": "phone number",  "required": false,
         "type": "phone"},
        {"key": "company","label": "company",       "required": false,
         "type": "text"},
        {"key": "issue",  "label": "what we can help with",
         "required": true, "type": "text"}
      ],
      "completion_message": "Thanks! Someone will reach out shortly.",
      "post_action_id": "<optional chatbot_actions.id to fire on completion>"
    }

Conversation runtime state:
    current_form_state = {
        skill_id, intent_id, current_field_index,
        started_at, fields_total
    }
    collected_data = { <field_key>: <value>, ... }   # final answers
    action_history = [ {action_id, success, status, fired_at, summary}, ... ]
    handoff_state  = { type, status, event_id, created_at }
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_RE = re.compile(r"^[\d+()\-\s]{7,}$")


# ────────────────────────────────────────────────────────────────────────
# Validation
# ────────────────────────────────────────────────────────────────────────

def validate_field(field_def: Dict[str, Any], raw: str) -> Tuple[bool, Optional[str], Any]:
    """Return (is_valid, error_message, normalized_value)."""
    raw = (raw or "").strip()
    required = bool(field_def.get("required"))
    ftype = (field_def.get("type") or "text").lower()

    if not raw:
        if required:
            return False, "This field is required.", None
        return True, None, None

    if ftype == "email":
        if not EMAIL_RE.match(raw):
            return False, "That doesn't look like a valid email address.", None
        return True, None, raw.lower()

    if ftype == "phone":
        if not PHONE_RE.match(raw):
            return False, "That doesn't look like a valid phone number.", None
        return True, None, raw

    if ftype == "number":
        try:
            return True, None, float(raw)
        except ValueError:
            return False, "Please provide a number.", None

    if ftype == "choice":
        choices = field_def.get("choices") or []
        if choices and raw.lower() not in [c.lower() for c in choices]:
            return False, f"Please choose one of: {', '.join(choices)}", None
        return True, None, raw

    return True, None, raw


# ────────────────────────────────────────────────────────────────────────
# Field navigation
# ────────────────────────────────────────────────────────────────────────

def _field_at(skill_config: Dict[str, Any], idx: int) -> Optional[Dict[str, Any]]:
    fields: List[Dict[str, Any]] = skill_config.get("fields") or []
    if 0 <= idx < len(fields):
        return fields[idx]
    return None


def prompt_for_field(field: Dict[str, Any]) -> str:
    label = field.get("label") or field.get("key", "field")
    if field.get("required"):
        return f"Could you share {label}?"
    return f"What's your {label}? (Type 'skip' to skip.)"


# ────────────────────────────────────────────────────────────────────────
# Public entrypoints
# ────────────────────────────────────────────────────────────────────────

async def start_form(
    db, *, conversation_id: str, tenant_id: str,
    intent: Dict[str, Any], skill: Dict[str, Any],
) -> str:
    """Initialise current_form_state on the conversation. Returns the
    first prompt to send to the user."""
    fields: List[Dict[str, Any]] = (skill.get("config") or {}).get("fields") or []
    state = {
        "skill_id": skill.get("id"),
        "intent_id": intent.get("id"),
        "current_field_index": 0,
        "fields_total": len(fields),
        "started_at": datetime.now(timezone.utc),
    }
    await db.chatbot_conversations.update_one(
        {"id": conversation_id, "tenant_id": tenant_id},
        {"$set": {"current_form_state": state}},
    )
    if not fields:
        return (skill.get("config") or {}).get(
            "completion_message", "Thanks!"
        )
    return prompt_for_field(fields[0])


async def advance_form(
    db, *, conversation_id: str, tenant_id: str,
    user_input: str, skill: Dict[str, Any],
    current_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Progress one slot. Returns:
        { mode: 'collecting' | 'completed' | 'invalid',
          prompt: str,
          collected: dict,
          field_key: str | None,
          completion_message: str | None,
          post_action_id: str | None }
    """
    skill_config = skill.get("config") or {}
    idx = int(current_state.get("current_field_index") or 0)
    field = _field_at(skill_config, idx)

    if not field:
        # Form has no remaining fields — finalise
        return await _finalise_form(
            db, conversation_id=conversation_id, tenant_id=tenant_id,
            skill_config=skill_config,
        )

    is_valid, err, value = validate_field(field, user_input)
    if not is_valid:
        return {
            "mode": "invalid",
            "prompt": f"{err} {prompt_for_field(field)}",
            "field_key": field.get("key"),
        }

    # Persist the value & advance
    update_set = {f"collected_data.{field['key']}": value}
    next_idx = idx + 1
    next_field = _field_at(skill_config, next_idx)
    update_set["current_form_state.current_field_index"] = next_idx
    await db.chatbot_conversations.update_one(
        {"id": conversation_id, "tenant_id": tenant_id},
        {"$set": update_set},
    )

    if next_field:
        return {
            "mode": "collecting",
            "prompt": prompt_for_field(next_field),
            "field_key": next_field.get("key"),
        }

    return await _finalise_form(
        db, conversation_id=conversation_id, tenant_id=tenant_id,
        skill_config=skill_config,
    )


async def _finalise_form(
    db, *, conversation_id: str, tenant_id: str, skill_config: Dict[str, Any],
) -> Dict[str, Any]:
    """Mark the form complete and return the closing prompt."""
    await db.chatbot_conversations.update_one(
        {"id": conversation_id, "tenant_id": tenant_id},
        {"$unset": {"current_form_state": ""}},
    )
    conv = await db.chatbot_conversations.find_one(
        {"id": conversation_id, "tenant_id": tenant_id},
        {"_id": 0, "collected_data": 1},
    ) or {}
    return {
        "mode": "completed",
        "prompt": skill_config.get(
            "completion_message", "Thanks — got everything we need!"
        ),
        "collected": conv.get("collected_data") or {},
        "post_action_id": skill_config.get("post_action_id"),
    }

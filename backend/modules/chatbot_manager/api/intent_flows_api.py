"""
Phase 6 — Intent Flows API.

Two endpoints:
  • POST /bots/{bot_id}/intents/{intent_id}/flow      — save flow_definition
  • POST /bots/{bot_id}/intents/{intent_id}/ai-generate-flow
                                                       — LLM-drafted flow

Reads/writes happen on the chatbot.intents[] subdocument.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
from server import db, User
from shared.auth import get_current_user
from ..services.flow_executor_service import (
    validate_flow, ALL_NODE_TYPES, N_START, N_END, N_SEND_MESSAGE,
    N_ASK_FIELD, N_SEARCH_KNOWLEDGE, N_ROUTE_ESCALATE,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Intent Flows"])


class FlowSavePayload(BaseModel):
    flow_definition: Dict[str, Any]


class AIGeneratePayload(BaseModel):
    prompt: str = Field(..., min_length=4, max_length=2000)


async def _load_bot(bot_id: str, tenant_id: str) -> Dict[str, Any]:
    bot = await db.chatbots.find_one(
        {"id": bot_id, "tenant_id": tenant_id}, {"_id": 0},
    )
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")
    return bot


def _find_intent(bot: Dict[str, Any], intent_id: str) -> Optional[Dict[str, Any]]:
    for it in (bot.get("intents") or []):
        if it.get("id") == intent_id:
            return it
    return None


@router.put("/bots/{bot_id}/intents/{intent_id}/flow")
async def save_intent_flow(
    bot_id: str,
    intent_id: str,
    payload: FlowSavePayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    bot = await _load_bot(bot_id, current_user.tenant_id)
    if not _find_intent(bot, intent_id):
        raise HTTPException(status_code=404, detail="Intent not found")
    ok, errors = validate_flow(payload.flow_definition or {})
    if not ok:
        raise HTTPException(
            status_code=422,
            detail={"message": "flow validation failed", "errors": errors},
        )
    res = await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": current_user.tenant_id, "intents.id": intent_id},
        {"$set": {
            "intents.$.flow_definition": payload.flow_definition,
            "updated_at": datetime.now(timezone.utc),
        }},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Intent not found")
    return {"success": True, "intent_id": intent_id}


@router.post("/bots/{bot_id}/intents/{intent_id}/ai-generate-flow")
async def ai_generate_flow(
    bot_id: str,
    intent_id: str,
    payload: AIGeneratePayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    bot = await _load_bot(bot_id, current_user.tenant_id)
    intent = _find_intent(bot, intent_id)
    if not intent:
        raise HTTPException(status_code=404, detail="Intent not found")

    # Build a strict, low-temperature prompt and ask LLM to emit JSON only.
    intent_name = intent.get("name") or intent_id
    intent_desc = intent.get("description") or ""
    sys_prompt = (
        "You are a flow-builder assistant for a no-code chatbot platform. "
        "Generate a JSON flow_definition that matches this exact shape: "
        '{"start_id":"<node_id>","nodes":[{"id":"<unique_id>","type":"<one of: '
        f'{", ".join(sorted(ALL_NODE_TYPES))}>",'
        '"config":{...},"next":"<next_node_id_or_null>"}]} '
        "Rules: every flow MUST start with a 'start' node and end with at "
        "least one 'end' node. Use 'send_message' (config.text) to talk, "
        "'ask_field' (config.variable, config.prompt) to collect data, "
        "'check_condition' (branches: [{var,op,value,next}], default_next), "
        "'search_knowledge' (config.query OR omit to use last user message), "
        "'crm_lookup'/'crm_create'/'crm_update' (config.action_id optional), "
        "'route_escalate' (config.handoff_type=live|deferred|ticket, "
        "scripted_response), 'webhook' (config.action_id), 'end' "
        "(config.closing_message). Keep flows concise (5–10 nodes). "
        "Return ONLY JSON, no prose, no markdown fences."
    )
    user_prompt = (
        f"Intent name: {intent_name}\n"
        f"Intent description: {intent_desc}\n\n"
        f"Customer requirement:\n{payload.prompt}\n\n"
        "Produce the flow_definition JSON now."
    )

    api_key = (
        os.environ.get("EMERGENT_LLM_KEY")
        or os.environ.get("GEMINI_API_KEY")
    )
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="LLM key not configured (EMERGENT_LLM_KEY or GEMINI_API_KEY)",
        )

    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(
            api_key=api_key,
            session_id=f"flowgen-{uuid.uuid4().hex[:8]}",
            system_message=sys_prompt,
        ).with_model("gemini", "gemini-2.5-flash")
        response_text = await chat.send_message(UserMessage(text=user_prompt))
    except Exception as exc:
        logger.warning("AI flow generation via emergent LLM failed: %s", exc)
        # Fallback: minimal hand-crafted flow so the UI keeps working.
        return _fallback_flow(payload.prompt)

    # Strip code fences if the model wrapped the JSON.
    raw = (response_text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        flow = json.loads(raw)
    except Exception as exc:
        logger.warning("AI flow JSON parse failed: %s — returning fallback", exc)
        return _fallback_flow(payload.prompt)

    ok, errors = validate_flow(flow)
    if not ok:
        # Surface validation errors but still return the draft so UI can fix.
        return {
            "flow_definition": flow,
            "valid": False,
            "errors": errors,
            "draft": True,
        }
    return {"flow_definition": flow, "valid": True, "errors": [], "draft": True}


def _fallback_flow(user_prompt: str) -> Dict[str, Any]:
    """Tiny safe flow used when the LLM is unavailable or returns garbage."""
    nid_start = "n-start"
    nid_msg = "n-msg"
    nid_end = "n-end"
    return {
        "flow_definition": {
            "start_id": nid_start,
            "nodes": [
                {"id": nid_start, "type": N_START, "next": nid_msg},
                {"id": nid_msg, "type": N_SEND_MESSAGE,
                 "config": {"text": "Let me help you with that."},
                 "next": nid_end},
                {"id": nid_end, "type": N_END,
                 "config": {"closing_message": "Anything else I can help with?"}},
            ],
        },
        "valid": True,
        "errors": [],
        "draft": True,
        "fallback": True,
    }

"""
Phase 6 — Test Console API.

POST /api/chatbot-manager/bots/{id}/test-chat
    Authenticated, tenant-scoped. Bypasses publish-status, domain allowlist,
    and rate limits so customers can iterate on draft bots.

Returns a *fat* debug envelope:
    {
        "conversation_id", "message",
        "intent_detected", "confidence_score",
        "flow_trace": [{node_id, type, ...}],
        "knowledge_hits": [{source_name, score, content}],
        "actions": [{node_id, type, success, status_code}],
        "handoff": {type, status, event_id} | null,
        "variables": {...},
        "event_log": [{ts, kind, ...}]
    }
"""
from __future__ import annotations

import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
from server import db, User
from shared.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Test Console"])

TEST_CONV_COLL = "chatbot_test_conversations"


class TestChatPayload(BaseModel):
    content: str
    conversation_id: Optional[str] = None
    prechat_data: Optional[Dict[str, Any]] = None


async def _load_bot(bot_id: str, tenant_id: str) -> Dict[str, Any]:
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id}, {"_id": 0})
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")
    return bot


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _generate_knowledge_answer(
    bot: Dict[str, Any],
    user_message: str,
    knowledge_hits: List[Dict[str, Any]],
    conversation: Dict[str, Any],
) -> Optional[str]:
    """Generate a knowledge-grounded answer using Gemini, mirroring the
    public chat handler's prompt assembly. Used by Test Console when the
    bot has knowledge sources but no flow ran."""
    api_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("EMERGENT_LLM_KEY")
    )
    if not api_key:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
    except Exception:
        return None

    persona = bot.get("persona") or {}
    identity = persona.get("identity") or f"You are {bot.get('name', 'a helpful assistant')}."
    parts: List[str] = [identity]
    if persona.get("tone"):
        parts.append(f"Tone: {persona['tone']}")
    parts.append("Use ONLY the knowledge below when answering. If the answer isn't in the knowledge, say you don't know.")
    parts.append("\nKnowledge:")
    for h in knowledge_hits[:4]:
        parts.append(f"- {h.get('content','')}")
    parts.append("\nRecent conversation:")
    for msg in (conversation.get("messages") or [])[-5:]:
        role = "User" if msg.get("role") == "user" else "Assistant"
        parts.append(f"{role}: {msg.get('content','')}")
    parts.append(f"\nUser: {user_message}")
    parts.append("Assistant:")

    model_name = bot.get("model") or "gemini-2.5-flash"
    if model_name in ("gemini-pro", "gemini-1.5-flash", "gemini-1.5-pro"):
        model_name = "gemini-2.5-flash"
    try:
        model = genai.GenerativeModel(model_name)
        resp = model.generate_content(
            "\n".join(parts),
            generation_config=genai.types.GenerationConfig(
                temperature=bot.get("temperature", 0.7),
                max_output_tokens=bot.get("max_tokens", 500),
            ),
        )
        return (resp.text or "").strip() or None
    except Exception as exc:
        logger.warning("knowledge LLM failed: %s", exc)
        return None


@router.post("/bots/{bot_id}/test-chat")
async def test_chat(
    bot_id: str,
    payload: TestChatPayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    bot = await _load_bot(bot_id, current_user.tenant_id)
    tenant_id = bot["tenant_id"]
    debug: Dict[str, Any] = {
        "flow_trace": [],
        "knowledge_hits": [],
        "actions": [],
        "handoff": None,
        "event_log": [],
        "variables": {},
    }

    def event(kind: str, **kw):
        debug["event_log"].append({"ts": _now(), "kind": kind, **kw})

    # Get / create a TEST conversation (separate collection, no analytics noise)
    if payload.conversation_id:
        conversation = await db[TEST_CONV_COLL].find_one(
            {"id": payload.conversation_id, "tenant_id": tenant_id}, {"_id": 0},
        )
        if not conversation:
            raise HTTPException(status_code=404, detail="Test conversation not found")
    else:
        conversation = {
            "id": str(uuid.uuid4()),
            "bot_id": bot_id,
            "tenant_id": tenant_id,
            "started_at": datetime.now(timezone.utc),
            "messages": [],
            "collected_data": {},
            "flow_state": None,
            "is_test": True,
        }
        await db[TEST_CONV_COLL].insert_one(dict(conversation))
        event("conversation_created", conversation_id=conversation["id"])

    conversation_id = conversation["id"]

    # ── Pre-chat gate (mirrors public chat semantics)
    if bot.get("pre_chat_form_enabled") and (bot.get("pre_chat_form_fields") or []):
        if not conversation.get("prechat_completed"):
            pre_chat_fields = [
                f for f in (bot.get("pre_chat_form_fields") or [])
                if (f.get("capture_mode") or "pre_chat") in ("pre_chat", "both")
            ]
            if pre_chat_fields:
                if payload.prechat_data:
                    import re as _re
                    missing: List[str] = []
                    invalid: List[str] = []
                    for f in pre_chat_fields:
                        name = f.get("name")
                        val = (payload.prechat_data or {}).get(name)
                        if f.get("required") and not val:
                            missing.append(name)
                            continue
                        rx = f.get("validation")
                        if val and rx:
                            try:
                                if not _re.match(rx, str(val)):
                                    invalid.append(name)
                            except _re.error:
                                pass
                    if missing or invalid:
                        return {
                            "conversation_id": conversation_id,
                            "message": ("Please fill all required fields." if missing
                                        else "Some fields don't match the expected format."),
                            "requires_prechat": True,
                            "prechat_fields": pre_chat_fields,
                            "missing_required": missing,
                            "invalid": invalid,
                            "debug": debug,
                        }
                    merged = {**(conversation.get("collected_data") or {}),
                              **(payload.prechat_data or {})}
                    await db[TEST_CONV_COLL].update_one(
                        {"id": conversation_id},
                        {"$set": {
                            "collected_data": merged,
                            "prechat_completed": True,
                        }},
                    )
                    conversation["collected_data"] = merged
                    conversation["prechat_completed"] = True
                    event("prechat_submitted", fields=list(payload.prechat_data.keys()))
                else:
                    return {
                        "conversation_id": conversation_id,
                        "message": bot.get("welcome_message") or "Welcome.",
                        "requires_prechat": True,
                        "prechat_fields": pre_chat_fields,
                        "debug": debug,
                    }

    # Persist user message
    await db[TEST_CONV_COLL].update_one(
        {"id": conversation_id},
        {"$push": {"messages": {
            "id": str(uuid.uuid4()),
            "role": "user",
            "content": payload.content,
            "timestamp": _now(),
        }}},
    )

    # Resume an active flow_state BEFORE re-classification
    conversation = await db[TEST_CONV_COLL].find_one(
        {"id": conversation_id}, {"_id": 0},
    )
    pinned = None
    if conversation.get("flow_state") and conversation["flow_state"].get("intent_id"):
        pinned = next(
            (it for it in (bot.get("intents") or [])
             if it.get("id") == conversation["flow_state"]["intent_id"]),
            None,
        )
        if pinned:
            event("flow_resume", intent=pinned.get("name"))

    matched_intent = pinned
    confidence = None

    # Classify if not resuming a flow
    if not matched_intent:
        from ..services.intent_classifier_service import classify_intent
        try:
            best, score = await classify_intent(
                user_message=payload.content,
                intents=bot.get("intents") or [],
            )
            if best:
                matched_intent = best
                confidence = score
                event(
                    "intent_classified",
                    intent=matched_intent.get("name"),
                    score=confidence,
                )
        except Exception as exc:
            logger.warning("test_chat: classify failed: %s", exc)

    # Knowledge hits (always run for visibility, even when flow handles dispatch)
    try:
        from ..services.semantic_retrieval_service import semantic_retrieve
        hits = await semantic_retrieve(
            db, tenant_id=tenant_id, bot_id=bot_id,
            query=payload.content, top_k=4,
            allowed_source_ids=(matched_intent or {}).get("allowed_source_ids") or None,
        )
        if hits:
            debug["knowledge_hits"] = [
                {
                    "source_name": h.get("source_name") or h.get("source_id"),
                    "source_type": h.get("source_type"),
                    "score": round(float(h.get("score") or 0), 4),
                    "content": (h.get("content") or "")[:280],
                }
                for h in hits
            ]
            event("knowledge_retrieved", count=len(hits))
    except Exception as exc:
        logger.warning("test_chat: retrieval failed: %s", exc)

    bot_message = None

    # Run flow if defined
    flow_def = (matched_intent or {}).get("flow_definition") or {}
    if matched_intent and (flow_def.get("nodes") or []):
        from ..services import flow_executor_service as _fx
        outcome = await _fx.start_or_resume_flow(
            db, bot=bot, conversation=conversation,
            intent=matched_intent, user_message=payload.content,
            conv_collection=TEST_CONV_COLL,
        )

        bot_message = outcome.get("message")
        meta = outcome.get("metadata") or {}
        debug["flow_trace"] = meta.get("nodes_executed") or []
        for a in meta.get("actions") or []:
            debug["actions"].append(a)
        if meta.get("handoff_event_id") or outcome.get("requires_handoff"):
            debug["handoff"] = {
                "type": meta.get("handoff_type"),
                "event_id": meta.get("handoff_event_id"),
                "status": "triggered",
            }
        event("flow_executed", nodes=len(debug["flow_trace"]))
    else:
        # ── Phase-6 fix: Test Console must mirror production runtime —
        # if knowledge was retrieved, generate a knowledge-grounded answer
        # via the same LLM path the public chat uses (else customers see
        # the fallback even when retrieval succeeded).
        if debug.get("knowledge_hits"):
            try:
                bot_message = await _generate_knowledge_answer(
                    bot, payload.content, debug["knowledge_hits"], conversation,
                )
                event("knowledge_answer_generated")
            except Exception as exc:
                logger.warning("test_chat: knowledge LLM call failed: %s", exc)
                bot_message = None
        if not bot_message:
            bot_message = (
                bot.get("fallback_message")
                or "I'm not sure I caught that. Could you rephrase?"
            )
            event("fallback_response")

    # Persist bot message
    await db[TEST_CONV_COLL].update_one(
        {"id": conversation_id},
        {"$push": {"messages": {
            "id": str(uuid.uuid4()),
            "role": "bot",
            "content": bot_message or "",
            "timestamp": _now(),
        }},
         "$set": {"intent_detected": (matched_intent or {}).get("name"),
                  "confidence_score": confidence}},
    )

    # Refresh variables for response
    refreshed = await db[TEST_CONV_COLL].find_one(
        {"id": conversation_id}, {"_id": 0},
    )
    debug["variables"] = refreshed.get("collected_data") or {}

    return {
        "conversation_id": conversation_id,
        "message": bot_message,
        "intent_detected": (matched_intent or {}).get("name"),
        "confidence_score": confidence,
        "requires_prechat": False,
        "debug": debug,
    }


@router.post("/bots/{bot_id}/test-chat/reset")
async def reset_test_conversation(
    bot_id: str,
    conversation_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a single test conversation OR all test conversations for a bot."""
    bot = await _load_bot(bot_id, current_user.tenant_id)
    flt = {"bot_id": bot["id"], "tenant_id": bot["tenant_id"]}
    if conversation_id:
        flt["id"] = conversation_id
    res = await db[TEST_CONV_COLL].delete_many(flt)
    return {"deleted": res.deleted_count}

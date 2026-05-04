"""
Phase 5 — Governance & Analytics Summary endpoints.

Two small surfaces required by the Bot Studio UI:

A. Governance / Publish review:
   - request_review: draft → pending_review
   - approve_review: pending_review → published (uses existing publish status)
   - reject_review: pending_review → draft + notes
   - audit log read

B. Analytics summary:
   Aggregates the metrics the new dashboard tab needs, in one round trip:
   conversations, intents, actions, handoffs, leads, tickets,
   top fallback topics.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
from server import db, User
from shared.auth import get_current_user
from ..services.audit_log_service import (
    log_chatbot_action, AUDIT_PUBLISH,
)

router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Governance"])


class ReviewRequestPayload(BaseModel):
    notes: Optional[str] = None


class ReviewDecisionPayload(BaseModel):
    notes: Optional[str] = None


async def _check_bot(bot_id: str, tenant_id: str) -> Dict[str, Any]:
    bot = await db.chatbots.find_one(
        {"id": bot_id, "tenant_id": tenant_id}, {"_id": 0},
    )
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")
    return bot


# ────────────────────────────────────────────────────────────────────────
# Governance — publish review flow
# ────────────────────────────────────────────────────────────────────────

@router.post("/bots/{bot_id}/review/request")
async def request_review(
    bot_id: str,
    payload: ReviewRequestPayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Submit a draft bot for review. Sets publish_state='pending_review'."""
    bot = await _check_bot(bot_id, current_user.tenant_id)
    if (bot.get("publish_state") or "draft") not in ("draft", "rejected"):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot request review from publish_state="
                   f"{bot.get('publish_state')!r}",
        )
    now = datetime.now(timezone.utc)
    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": current_user.tenant_id},
        {"$set": {
            "publish_state": "pending_review",
            "last_review_requested_at": now,
            "last_review_notes": payload.notes,
            "updated_at": now,
        }},
    )
    await log_chatbot_action(
        db, tenant_id=current_user.tenant_id, bot_id=bot_id,
        action_type="review_requested",
        actor_id=current_user.id,
        metadata={"notes": payload.notes},
    )
    return {"success": True, "publish_state": "pending_review"}


@router.post("/bots/{bot_id}/review/approve")
async def approve_review(
    bot_id: str,
    payload: ReviewDecisionPayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Approve a pending-review bot. Sets publish_state='published' AND
    flips the runtime status to PUBLISHED via the canonical transition."""
    from ..models.chatbot import BotStatus, BOT_STATUS_TRANSITIONS

    bot = await _check_bot(bot_id, current_user.tenant_id)
    if bot.get("publish_state") != "pending_review":
        raise HTTPException(
            status_code=409,
            detail=f"Bot is not pending review (state={bot.get('publish_state')!r})",
        )
    now = datetime.now(timezone.utc)

    # Try to flip runtime status to PUBLISHED if the transition is allowed
    new_status = bot.get("status") or BotStatus.DRAFT.value
    try:
        current = BotStatus(new_status)
    except ValueError:
        current = BotStatus.DRAFT
    runtime_update: Dict[str, Any] = {
        "publish_state": "published",
        "last_review_decided_at": now,
        "last_review_decided_by": current_user.id,
        "last_review_notes": payload.notes,
        "updated_at": now,
    }
    if BotStatus.PUBLISHED in BOT_STATUS_TRANSITIONS.get(current, set()):
        runtime_update["status"] = BotStatus.PUBLISHED.value

    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": current_user.tenant_id},
        {"$set": runtime_update},
    )
    await log_chatbot_action(
        db, tenant_id=current_user.tenant_id, bot_id=bot_id,
        action_type=AUDIT_PUBLISH,
        actor_id=current_user.id,
        metadata={"reviewed": True, "notes": payload.notes},
    )
    return {"success": True, "publish_state": "published",
            "status": runtime_update.get("status", new_status)}


@router.post("/bots/{bot_id}/review/reject")
async def reject_review(
    bot_id: str,
    payload: ReviewDecisionPayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    bot = await _check_bot(bot_id, current_user.tenant_id)
    if bot.get("publish_state") != "pending_review":
        raise HTTPException(status_code=409, detail="Bot is not pending review")
    now = datetime.now(timezone.utc)
    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": current_user.tenant_id},
        {"$set": {
            "publish_state": "rejected",
            "last_review_decided_at": now,
            "last_review_decided_by": current_user.id,
            "last_review_notes": payload.notes,
            "updated_at": now,
        }},
    )
    await log_chatbot_action(
        db, tenant_id=current_user.tenant_id, bot_id=bot_id,
        action_type="review_rejected",
        actor_id=current_user.id,
        metadata={"notes": payload.notes},
    )
    return {"success": True, "publish_state": "rejected"}


@router.get("/bots/{bot_id}/audit-logs")
async def list_audit_logs(
    bot_id: str,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Read recent audit logs for a single bot."""
    await _check_bot(bot_id, current_user.tenant_id)
    cur = db.chatbot_audit_logs.find(
        {"tenant_id": current_user.tenant_id, "bot_id": bot_id},
        {"_id": 0},
    ).sort("created_at", -1).limit(min(max(limit, 1), 500))
    return await cur.to_list(length=500)


# ────────────────────────────────────────────────────────────────────────
# Analytics summary (single endpoint, multi-source rollup)
# ────────────────────────────────────────────────────────────────────────

@router.get("/bots/{bot_id}/analytics/summary")
async def analytics_summary(
    bot_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Aggregated dashboard metrics for one bot.

    Reads from chatbot_conversations, chatbot_action_logs,
    chatbot_handoff_events, object_records (chatbot-sourced).
    """
    await _check_bot(bot_id, current_user.tenant_id)
    tid = current_user.tenant_id

    # Conversations
    total_convs = await db.chatbot_conversations.count_documents(
        {"tenant_id": tid, "bot_id": bot_id},
    )

    # Top intents (last 1000 conversations)
    intent_counts: Dict[str, int] = {}
    async for c in db.chatbot_conversations.find(
        {"tenant_id": tid, "bot_id": bot_id, "intent_detected": {"$ne": None}},
        {"_id": 0, "intent_detected": 1},
    ).sort("started_at", -1).limit(1000):
        k = c.get("intent_detected")
        if k:
            intent_counts[k] = intent_counts.get(k, 0) + 1
    top_intents = sorted(
        [{"intent": k, "count": v} for k, v in intent_counts.items()],
        key=lambda x: x["count"], reverse=True,
    )[:10]

    # Top fallback topics (low confidence or no intent → use first user msg)
    fallback_topics: Dict[str, int] = {}
    async for c in db.chatbot_conversations.find(
        {"tenant_id": tid, "bot_id": bot_id,
         "$or": [
             {"intent_detected": None},
             {"confidence_score": {"$lt": 0.55}},
         ]},
        {"_id": 0, "messages": 1},
    ).sort("started_at", -1).limit(500):
        for m in (c.get("messages") or [])[:1]:
            if m.get("role") == "user":
                topic = (m.get("content") or "")[:60].strip().lower()
                if topic:
                    fallback_topics[topic] = fallback_topics.get(topic, 0) + 1
                break
    top_fallback = sorted(
        [{"topic": k, "count": v} for k, v in fallback_topics.items()],
        key=lambda x: x["count"], reverse=True,
    )[:10]

    # Action usage + success/failure
    action_usage: Dict[str, Dict[str, int]] = {}
    async for log in db.chatbot_action_logs.find(
        {"tenant_id": tid, "bot_id": bot_id},
        {"_id": 0, "action_id": 1, "success": 1},
    ).sort("created_at", -1).limit(2000):
        aid = log.get("action_id") or "unknown"
        bucket = action_usage.setdefault(aid, {"success": 0, "failure": 0})
        if log.get("success"):
            bucket["success"] += 1
        else:
            bucket["failure"] += 1
    actions_total_success = sum(v["success"] for v in action_usage.values())
    actions_total_failure = sum(v["failure"] for v in action_usage.values())

    # Handoff volume + resolution
    handoff_pipeline = [
        {"$match": {"tenant_id": tid, "bot_id": bot_id}},
        {"$group": {"_id": "$handoff_status", "count": {"$sum": 1}}},
    ]
    handoff_by_status: Dict[str, int] = {}
    async for d in db.chatbot_handoff_events.aggregate(handoff_pipeline):
        handoff_by_status[d["_id"] or "unknown"] = d["count"]
    handoff_total = sum(handoff_by_status.values())
    handoff_resolved = handoff_by_status.get("resolved", 0)

    # CRM rollup — leads & tickets created via this bot's conversations
    leads_created = await db.object_records.count_documents({
        "tenant_id": tid, "object_name": "lead", "source": "chatbot",
    })
    tickets_created = await db.object_records.count_documents({
        "tenant_id": tid, "object_name": "ticket", "source": "chatbot",
    })

    return {
        "bot_id": bot_id,
        "conversations": {"total": total_convs},
        "intents": {"top": top_intents},
        "fallback_topics": {"top": top_fallback},
        "actions": {
            "by_action": [
                {"action_id": k, **v} for k, v in action_usage.items()
            ],
            "total_success": actions_total_success,
            "total_failure": actions_total_failure,
            "success_rate": (
                round(actions_total_success / (actions_total_success + actions_total_failure), 3)
                if (actions_total_success + actions_total_failure) else None
            ),
        },
        "handoffs": {
            "total": handoff_total,
            "by_status": handoff_by_status,
            "resolved": handoff_resolved,
            "resolution_rate": (
                round(handoff_resolved / handoff_total, 3) if handoff_total else None
            ),
        },
        "crm": {
            "leads_created": leads_created,
            "tickets_created": tickets_created,
        },
        "computed_at": datetime.now(timezone.utc).isoformat(),
    }

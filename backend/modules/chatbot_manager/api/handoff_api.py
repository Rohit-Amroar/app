"""
Phase 4 — Handoff events API.

Read access for an internal "agent" surface (future build) plus a manual
trigger endpoint and a resolve endpoint.
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
from server import db, User
from shared.auth import get_current_user
from ..services.handoff_service import (
    create_handoff_event, resolve_handoff,
    HANDOFF_COLLECTION, LIVE, DEFERRED, TICKET,
    STATUS_RESOLVED, STATUS_ABANDONED,
)

router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Handoff"])


class HandoffTriggerPayload(BaseModel):
    conversation_id: str
    handoff_type: str = LIVE     # live | deferred | ticket
    intent_detected: Optional[str] = None
    priority: str = "normal"
    reason: Optional[str] = None


class HandoffResolvePayload(BaseModel):
    agent_id: Optional[str] = None
    resolution_status: str = STATUS_RESOLVED


async def _check_bot(bot_id: str, tenant_id: str) -> None:
    bot = await db.chatbots.find_one(
        {"id": bot_id, "tenant_id": tenant_id}, {"_id": 0, "id": 1},
    )
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")


@router.post("/bots/{bot_id}/handoff-events", status_code=201)
async def trigger_handoff(
    bot_id: str,
    payload: HandoffTriggerPayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Manually open a handoff event (for admin tools / testing)."""
    await _check_bot(bot_id, current_user.tenant_id)
    if payload.handoff_type not in (LIVE, DEFERRED, TICKET):
        raise HTTPException(status_code=400, detail="Invalid handoff_type")
    event = await create_handoff_event(
        db,
        tenant_id=current_user.tenant_id,
        bot_id=bot_id,
        conversation_id=payload.conversation_id,
        handoff_type=payload.handoff_type,
        intent_detected=payload.intent_detected,
        priority=payload.priority,
        reason=payload.reason,
    )
    return event


@router.get("/bots/{bot_id}/handoff-events")
async def list_handoff_events(
    bot_id: str,
    handoff_status: Optional[str] = Query(None),
    limit: int = 50,
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    await _check_bot(bot_id, current_user.tenant_id)
    q: Dict[str, Any] = {
        "tenant_id": current_user.tenant_id, "bot_id": bot_id,
    }
    if handoff_status:
        q["handoff_status"] = handoff_status
    cur = db[HANDOFF_COLLECTION].find(
        q, {"_id": 0},
    ).sort("created_at", -1).limit(min(max(limit, 1), 200))
    return await cur.to_list(length=200)


@router.get("/bots/{bot_id}/handoff-events/{event_id}")
async def get_handoff_event(
    bot_id: str,
    event_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    await _check_bot(bot_id, current_user.tenant_id)
    event = await db[HANDOFF_COLLECTION].find_one({
        "id": event_id, "tenant_id": current_user.tenant_id, "bot_id": bot_id,
    }, {"_id": 0})
    if not event:
        raise HTTPException(status_code=404, detail="Handoff event not found")
    return event


@router.post("/bots/{bot_id}/handoff-events/{event_id}/resolve")
async def resolve_handoff_event(
    bot_id: str,
    event_id: str,
    payload: HandoffResolvePayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    await _check_bot(bot_id, current_user.tenant_id)
    if payload.resolution_status not in (STATUS_RESOLVED, STATUS_ABANDONED):
        raise HTTPException(
            status_code=400,
            detail=f"resolution_status must be {STATUS_RESOLVED} or {STATUS_ABANDONED}",
        )
    result = await resolve_handoff(
        db, tenant_id=current_user.tenant_id, event_id=event_id,
        agent_id=payload.agent_id or current_user.id,
        resolution_status=payload.resolution_status,
    )
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result

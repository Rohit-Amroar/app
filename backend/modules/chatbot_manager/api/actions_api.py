"""
Phase 3 — Actions CRUD + manual test-fire API.

Actions live in `chatbot_actions`. Only `webhook` is fully wired; the
`create_lead` and `create_ticket` types are accepted by the API but
return structured "not_implemented" results from the executor (Phase 3
deliberately defers full CRM/ticket integration).
"""
from __future__ import annotations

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
from ..models.chatbot import ActionType
from ..services.action_executor_service import (
    execute_action, ACTION_LOGS_COLLECTION,
)

router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Actions"])

ACTIONS_COLLECTION = "chatbot_actions"


class ActionCreate(BaseModel):
    name: str
    action_type: ActionType
    config: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class ActionUpdate(BaseModel):
    name: Optional[str] = None
    action_type: Optional[ActionType] = None
    config: Optional[Dict[str, Any]] = None
    enabled: Optional[bool] = None


class ActionTestPayload(BaseModel):
    payload: Dict[str, Any] = Field(default_factory=dict)


async def _check_bot(bot_id: str, tenant_id: str) -> None:
    bot = await db.chatbots.find_one(
        {"id": bot_id, "tenant_id": tenant_id}, {"_id": 0, "id": 1},
    )
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")


@router.get("/bots/{bot_id}/actions")
async def list_actions(
    bot_id: str,
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    await _check_bot(bot_id, current_user.tenant_id)
    cur = db[ACTIONS_COLLECTION].find(
        {"tenant_id": current_user.tenant_id, "bot_id": bot_id},
        {"_id": 0},
    ).sort("created_at", 1)
    return await cur.to_list(length=200)


@router.post("/bots/{bot_id}/actions", status_code=201)
async def create_action(
    bot_id: str,
    payload: ActionCreate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    await _check_bot(bot_id, current_user.tenant_id)
    now = datetime.now(timezone.utc)
    doc = {
        "id": str(uuid.uuid4()),
        "tenant_id": current_user.tenant_id,
        "bot_id": bot_id,
        "name": payload.name,
        "action_type": payload.action_type.value,
        "config": payload.config,
        "enabled": payload.enabled,
        "created_at": now,
        "updated_at": now,
    }
    await db[ACTIONS_COLLECTION].insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.put("/bots/{bot_id}/actions/{action_id}")
async def update_action(
    bot_id: str,
    action_id: str,
    payload: ActionUpdate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    await _check_bot(bot_id, current_user.tenant_id)
    update = {k: (v.value if hasattr(v, "value") else v)
              for k, v in payload.dict(exclude_unset=True).items()}
    if not update:
        raise HTTPException(status_code=400, detail="No fields to update")
    update["updated_at"] = datetime.now(timezone.utc)
    res = await db[ACTIONS_COLLECTION].update_one(
        {"id": action_id, "tenant_id": current_user.tenant_id, "bot_id": bot_id},
        {"$set": update},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Action not found")
    return await db[ACTIONS_COLLECTION].find_one({"id": action_id}, {"_id": 0})


@router.delete("/bots/{bot_id}/actions/{action_id}", status_code=204)
async def delete_action(
    bot_id: str,
    action_id: str,
    current_user: User = Depends(get_current_user),
):
    await _check_bot(bot_id, current_user.tenant_id)
    res = await db[ACTIONS_COLLECTION].delete_one({
        "id": action_id, "tenant_id": current_user.tenant_id, "bot_id": bot_id,
    })
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Action not found")


@router.post("/bots/{bot_id}/actions/{action_id}/test")
async def test_fire_action(
    bot_id: str,
    action_id: str,
    payload: ActionTestPayload,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Manually fire an action for testing. Always writes a log row."""
    await _check_bot(bot_id, current_user.tenant_id)
    action = await db[ACTIONS_COLLECTION].find_one({
        "id": action_id, "tenant_id": current_user.tenant_id, "bot_id": bot_id,
    }, {"_id": 0})
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    return await execute_action(
        db,
        action=action,
        tenant_id=current_user.tenant_id,
        bot_id=bot_id,
        conversation_id=None,
        extra_payload={"test_fire_by": current_user.id, **(payload.payload or {})},
    )


@router.get("/bots/{bot_id}/action-logs")
async def list_action_logs(
    bot_id: str,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return recent action execution logs for this bot."""
    await _check_bot(bot_id, current_user.tenant_id)
    cur = db[ACTION_LOGS_COLLECTION].find(
        {"tenant_id": current_user.tenant_id, "bot_id": bot_id},
        {"_id": 0},
    ).sort("created_at", -1).limit(min(max(limit, 1), 200))
    return await cur.to_list(length=200)

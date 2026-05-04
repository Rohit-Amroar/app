"""
Phase 3 — Skills CRUD API.

Skills are reusable execution bindings that an Intent can route to.
Stored in `chatbot_skills` (one collection, scoped by tenant_id + bot_id).
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
from server import db, User
from shared.auth import get_current_user
from ..models.chatbot import SkillType

router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Skills"])

SKILLS_COLLECTION = "chatbot_skills"


class SkillCreate(BaseModel):
    name: str
    skill_type: SkillType
    config: Dict[str, Any] = Field(default_factory=dict)


class SkillUpdate(BaseModel):
    name: Optional[str] = None
    skill_type: Optional[SkillType] = None
    config: Optional[Dict[str, Any]] = None


async def _check_bot(bot_id: str, tenant_id: str) -> None:
    bot = await db.chatbots.find_one(
        {"id": bot_id, "tenant_id": tenant_id}, {"_id": 0, "id": 1},
    )
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")


@router.get("/bots/{bot_id}/skills")
async def list_skills(
    bot_id: str,
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    await _check_bot(bot_id, current_user.tenant_id)
    cur = db[SKILLS_COLLECTION].find(
        {"tenant_id": current_user.tenant_id, "bot_id": bot_id},
        {"_id": 0},
    ).sort("created_at", 1)
    return await cur.to_list(length=200)


@router.post("/bots/{bot_id}/skills", status_code=201)
async def create_skill(
    bot_id: str,
    payload: SkillCreate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    await _check_bot(bot_id, current_user.tenant_id)
    now = datetime.now(timezone.utc)
    doc = {
        "id": str(uuid.uuid4()),
        "tenant_id": current_user.tenant_id,
        "bot_id": bot_id,
        "name": payload.name,
        "skill_type": payload.skill_type.value,
        "config": payload.config,
        "created_at": now,
        "updated_at": now,
    }
    await db[SKILLS_COLLECTION].insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.put("/bots/{bot_id}/skills/{skill_id}")
async def update_skill(
    bot_id: str,
    skill_id: str,
    payload: SkillUpdate,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    await _check_bot(bot_id, current_user.tenant_id)
    update = {k: (v.value if hasattr(v, "value") else v)
              for k, v in payload.dict(exclude_unset=True).items()}
    if not update:
        raise HTTPException(status_code=400, detail="No fields to update")
    update["updated_at"] = datetime.now(timezone.utc)
    res = await db[SKILLS_COLLECTION].update_one(
        {"id": skill_id, "tenant_id": current_user.tenant_id, "bot_id": bot_id},
        {"$set": update},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Skill not found")
    doc = await db[SKILLS_COLLECTION].find_one(
        {"id": skill_id}, {"_id": 0},
    )
    return doc


@router.delete("/bots/{bot_id}/skills/{skill_id}", status_code=204)
async def delete_skill(
    bot_id: str,
    skill_id: str,
    current_user: User = Depends(get_current_user),
):
    await _check_bot(bot_id, current_user.tenant_id)
    res = await db[SKILLS_COLLECTION].delete_one({
        "id": skill_id, "tenant_id": current_user.tenant_id, "bot_id": bot_id,
    })
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Skill not found")

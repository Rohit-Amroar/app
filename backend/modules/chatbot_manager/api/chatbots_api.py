"""
Chatbot CRUD API
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Request
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from motor.motor_asyncio import AsyncIOMotorDatabase

# Import from server.py
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from server import db, User
from shared.auth import get_current_user
from shared.services.license_enforcement import require_module_license, ModuleKey
from ..models.chatbot import (
    Chatbot, ChatbotCreate, ChatbotUpdate, BotStatus,
    KnowledgeSource, Intent, Channel,
    BOT_STATUS_TRANSITIONS, can_serve_traffic,
)
from ..models.conversation import ConversationMetrics, Conversation, Message
from ..services.knowledge_retrieval_service import KnowledgeRetrievalService
from ..services.audit_log_service import (
    log_chatbot_action,
    AUDIT_CREATE, AUDIT_UPDATE, AUDIT_DELETE,
    AUDIT_PUBLISH, AUDIT_PAUSE, AUDIT_ARCHIVE, AUDIT_DUPLICATE,
)
from ..services.public_chat_security import (
    assert_origin_allowed, enforce_rate_limit,
)
from pydantic import BaseModel
import google.generativeai as genai

# Configure Gemini
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

router = APIRouter(prefix="/chatbot-manager", tags=["Chatbot Manager"])

# Initialize knowledge retrieval service
knowledge_service = KnowledgeRetrievalService(db)


class ChatMessage(BaseModel):
    content: str
    prechat_data: Optional[dict] = None


class ChatResponse(BaseModel):
    message: str
    conversation_id: str
    requires_prechat: Optional[bool] = None
    prechat_fields: Optional[List[dict]] = None
    intent_detected: Optional[str] = None
    confidence_score: Optional[float] = None
    requires_handoff: Optional[bool] = None
    metadata: Optional[dict] = None


@router.get("/bots", response_model=List[Chatbot])
@require_module_license(ModuleKey.CHATBOT_MANAGER)
async def list_bots(
    current_user: User = Depends(get_current_user),
    status: Optional[str] = None
):
    """List all chatbots for current tenant"""
    tenant_id = current_user.tenant_id
    
    query = {"tenant_id": tenant_id}
    if status:
        query["status"] = status
    
    bots = await db.chatbots.find(query).sort("created_at", -1).to_list(length=None)
    return [Chatbot(**bot) for bot in bots]


@router.post("/bots", response_model=Chatbot, status_code=status.HTTP_201_CREATED)
async def create_bot(
    bot_data: ChatbotCreate,
    current_user: User = Depends(get_current_user)
):
    """Create a new chatbot"""
    tenant_id = current_user.tenant_id
    user_id = current_user.id
    
    bot = Chatbot(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        created_by=user_id,
        updated_by=user_id,
        **bot_data.dict()
    )
    
    await db.chatbots.insert_one(bot.dict())
    await log_chatbot_action(
        db, tenant_id=tenant_id, bot_id=bot.id, action_type=AUDIT_CREATE,
        actor_id=user_id, metadata={"name": bot.name},
    )
    return bot


async def _refresh_intent_embeddings(bot_id: str, tenant_id: str) -> None:
    """Re-embed every intent's training phrases. Called whenever an update
    payload includes `intents`. Phase 3."""
    from ..services.intent_classifier_service import index_intent_phrases
    bot = await db.chatbots.find_one(
        {"id": bot_id, "tenant_id": tenant_id},
        {"_id": 0, "intents": 1},
    )
    if not bot:
        return
    intents = bot.get("intents") or []
    if not intents:
        return
    refreshed = []
    for intent in intents:
        if isinstance(intent, dict):
            refreshed.append(await index_intent_phrases(intent))
        else:
            refreshed.append(intent)
    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": tenant_id},
        {"$set": {"intents": refreshed}},
    )


@router.get("/bots/{bot_id}", response_model=Chatbot)
async def get_bot(
    bot_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get chatbot by ID"""
    tenant_id = current_user.tenant_id
    
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found"
        )
    
    return Chatbot(**bot)


@router.put("/bots/{bot_id}", response_model=Chatbot)
async def update_bot(
    bot_id: str,
    bot_update: ChatbotUpdate,
    current_user: User = Depends(get_current_user)
):
    """Update chatbot"""
    tenant_id = current_user.tenant_id
    user_id = current_user.id
    
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found"
        )
    
    update_data = bot_update.dict(exclude_unset=True)
    # Status transitions are exclusive responsibility of the dedicated
    # /publish, /pause, /archive endpoints. Block silent overrides via PUT.
    update_data.pop("status", None)
    intents_changed = "intents" in update_data
    update_data["updated_at"] = datetime.now(timezone.utc)
    update_data["updated_by"] = user_id
    
    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": tenant_id},
        {"$set": update_data}
    )
    await log_chatbot_action(
        db, tenant_id=tenant_id, bot_id=bot_id, action_type=AUDIT_UPDATE,
        actor_id=user_id, metadata={"fields": list(update_data.keys())},
    )

    # Phase 3 — when intents are touched, regenerate phrase embeddings
    if intents_changed:
        try:
            await _refresh_intent_embeddings(bot_id, tenant_id)
        except Exception as _e:  # noqa: BLE001
            pass
    
    updated_bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    return Chatbot(**updated_bot)


@router.delete("/bots/{bot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bot(
    bot_id: str,
    current_user: User = Depends(get_current_user)
):
    """Delete chatbot"""
    tenant_id = current_user.tenant_id
    
    result = await db.chatbots.delete_one({"id": bot_id, "tenant_id": tenant_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found"
        )
    
    # Also delete associated conversations
    await db.chatbot_conversations.delete_many({"bot_id": bot_id, "tenant_id": tenant_id})
    
    await log_chatbot_action(
        db, tenant_id=tenant_id, bot_id=bot_id, action_type=AUDIT_DELETE,
        actor_id=current_user.id,
    )
    return None


@router.post("/bots/{bot_id}/duplicate", response_model=Chatbot)
async def duplicate_bot(
    bot_id: str,
    current_user: User = Depends(get_current_user)
):
    """Duplicate a chatbot — creates a new draft copy with all config, knowledge
    sources, intents and channels carried over. Conversation history and
    metrics are NOT carried over."""
    tenant_id = current_user.tenant_id
    user_id = current_user.id
    
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found"
        )
    
    # Build new bot via Pydantic to drop _id and metric counters.
    # IMPORTANT: Pydantic v1 .copy() is shallow — nested KnowledgeSource /
    # Intent / Channel objects share references with the original. We use
    # an explicit deep clone here AND regenerate per-source / per-intent
    # IDs so subsequent edits on the duplicate cannot mutate the original
    # in memory or collide on ID-based lookups.
    import copy as _copy
    source = Chatbot(**bot)
    cloned_sources = _copy.deepcopy(source.knowledge_sources or [])
    for ks in cloned_sources:
        ks.id = str(uuid.uuid4())
    cloned_intents = _copy.deepcopy(source.intents or [])
    for it in cloned_intents:
        it.id = str(uuid.uuid4())
    cloned_channels = _copy.deepcopy(source.channels or [])
    cloned_persona = _copy.deepcopy(source.persona)
    cloned_handoff = _copy.deepcopy(source.handoff_config or {})
    cloned_allowed_domains = list(source.allowed_domains or [])

    new_bot = source.copy(update={
        "id": str(uuid.uuid4()),
        "name": f"{source.name} Copy",
        "status": BotStatus.DRAFT,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "created_by": user_id,
        "updated_by": user_id,
        "total_conversations": 0,
        "resolved_count": 0,
        "handoff_count": 0,
        "avg_csat": None,
        "last_activity": None,
        "knowledge_sources": cloned_sources,
        "intents": cloned_intents,
        "channels": cloned_channels,
        "persona": cloned_persona,
        "handoff_config": cloned_handoff,
        "allowed_domains": cloned_allowed_domains,
    })
    
    await db.chatbots.insert_one(new_bot.dict())
    await log_chatbot_action(
        db, tenant_id=tenant_id, bot_id=new_bot.id, action_type=AUDIT_DUPLICATE,
        actor_id=user_id, metadata={"source_bot_id": bot_id, "name": new_bot.name},
    )
    return new_bot


# ────────────────────────────────────────────────────────────────────────────
# Phase 1 — Status transition routes
# ────────────────────────────────────────────────────────────────────────────

async def _transition_bot_status(
    bot_id: str, tenant_id: str, user_id: str,
    target: BotStatus, audit_action: str,
) -> Chatbot:
    """Apply a status transition with validation + audit logging."""
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    current_raw = bot.get("status") or BotStatus.DRAFT.value
    try:
        current = BotStatus(current_raw)
    except ValueError:
        current = BotStatus.DRAFT

    allowed = BOT_STATUS_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise HTTPException(
            status_code=409,
            detail=f"Invalid status transition: {current.value} → {target.value}",
        )

    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": tenant_id},
        {"$set": {
            "status": target.value,
            "updated_at": datetime.now(timezone.utc),
            "updated_by": user_id,
        }},
    )
    await log_chatbot_action(
        db, tenant_id=tenant_id, bot_id=bot_id, action_type=audit_action,
        actor_id=user_id,
        metadata={"from": current.value, "to": target.value},
    )
    updated = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    return Chatbot(**updated)


@router.post("/bots/{bot_id}/publish", response_model=Chatbot)
async def publish_bot(
    bot_id: str,
    current_user: User = Depends(get_current_user),
):
    """Publish bot. Allowed transitions: draft→published, paused→published."""
    return await _transition_bot_status(
        bot_id, current_user.tenant_id, current_user.id,
        BotStatus.PUBLISHED, AUDIT_PUBLISH,
    )


@router.post("/bots/{bot_id}/pause", response_model=Chatbot)
async def pause_bot(
    bot_id: str,
    current_user: User = Depends(get_current_user),
):
    """Pause bot. Allowed transitions: published→paused, active→paused."""
    return await _transition_bot_status(
        bot_id, current_user.tenant_id, current_user.id,
        BotStatus.PAUSED, AUDIT_PAUSE,
    )


@router.post("/bots/{bot_id}/archive", response_model=Chatbot)
async def archive_bot(
    bot_id: str,
    current_user: User = Depends(get_current_user),
):
    """Archive bot (terminal). Allowed transitions: any non-archived → archived."""
    return await _transition_bot_status(
        bot_id, current_user.tenant_id, current_user.id,
        BotStatus.ARCHIVED, AUDIT_ARCHIVE,
    )


@router.patch("/bots/{bot_id}/toggle-status", response_model=Chatbot)
async def toggle_bot_status(
    bot_id: str,
    current_user: User = Depends(get_current_user)
):
    """[Legacy] Toggle bot between published/active and paused.

    Kept for backward compatibility with existing UI. New code should use
    the explicit /publish, /pause, /archive routes.
    """
    tenant_id = current_user.tenant_id
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    if not bot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    current = bot.get("status")
    if current == BotStatus.PAUSED.value:
        target, audit_action = BotStatus.PUBLISHED, AUDIT_PUBLISH
    elif current in (BotStatus.PUBLISHED.value, BotStatus.ACTIVE.value):
        target, audit_action = BotStatus.PAUSED, AUDIT_PAUSE
    else:
        # draft / archived — caller should use explicit routes
        raise HTTPException(
            status_code=409,
            detail=f"Cannot toggle from status '{current}'. Use /publish, /pause, /archive.",
        )

    return await _transition_bot_status(
        bot_id, tenant_id, current_user.id, target, audit_action,
    )


@router.get("/bots/{bot_id}/metrics", response_model=ConversationMetrics)
async def get_bot_metrics(
    bot_id: str,
    days: int = 7,
    current_user: User = Depends(get_current_user)
):
    """Get bot metrics for specified period"""
    tenant_id = current_user.tenant_id
    
    bot = await db.chatbots.find_one({"id": bot_id, "tenant_id": tenant_id})
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found"
        )
    
    period_start = datetime.now(timezone.utc) - timedelta(days=days)
    period_end = datetime.now(timezone.utc)
    
    # Get conversations in period
    conversations = await db.chatbot_conversations.find({
        "bot_id": bot_id,
        "tenant_id": tenant_id,
        "started_at": {"$gte": period_start, "$lte": period_end}
    }).to_list(length=None)
    
    total = len(conversations)
    active = len([c for c in conversations if c.get("status") == "active"])
    resolved = len([c for c in conversations if c.get("status") == "resolved"])
    handoffs = len([c for c in conversations if c.get("handoff_requested", False)])
    
    # Calculate averages
    csat_scores = [c.get("csat_score") for c in conversations if c.get("csat_score")]
    avg_csat = sum(csat_scores) / len(csat_scores) if csat_scores else None
    
    durations = [c.get("duration_seconds") for c in conversations if c.get("duration_seconds")]
    avg_duration = sum(durations) / len(durations) if durations else None
    
    # Top intents
    intents = {}
    for conv in conversations:
        intent = conv.get("intent_detected")
        if intent:
            intents[intent] = intents.get(intent, 0) + 1
    
    top_intents = [
        {"name": intent, "count": count}
        for intent, count in sorted(intents.items(), key=lambda x: x[1], reverse=True)[:5]
    ]
    
    failed = len([c for c in conversations if c.get("confidence_score", 1.0) < 0.5])


@router.get("/bots/{bot_id}/public")
async def get_bot_public(bot_id: str):
    """Public endpoint to get bot info (no auth required)"""
    bot = await db.chatbots.find_one({"id": bot_id})
    if not bot or bot.get("status") != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found or inactive"
        )
    
    # Return only necessary public info
    return {
        "id": bot["id"],
        "name": bot["name"],
        "avatar_url": bot.get("avatar_url"),
        "welcome_message": bot.get("welcome_message", "Hello! How can I help you today?"),
        "fallback_message": bot.get("fallback_message", "I'm not sure I understand."),
        "model": bot.get("model", "gemini-2.5-flash"),
        "temperature": bot.get("temperature", 0.7),
        "max_tokens": bot.get("max_tokens", 500)
    }


@router.post("/bots/{bot_id}/chat", response_model=ChatResponse)
async def chat_with_bot(
    bot_id: str,
    message: ChatMessage,
    request: Request,
    conversation_id: Optional[str] = None,
):
    """Public chat endpoint (no auth — used by embedded widget).

    Phase 1 protections:
      • Bot must be in `published` (legacy `active`) status
      • Origin / Referer must be on `bot.allowed_domains` (if configured)
      • Sliding-window rate limit per IP and per bot
    """
    # Get bot
    bot = await db.chatbots.find_one({"id": bot_id})
    if not bot or not can_serve_traffic(bot.get("status", "")):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found or not published"
        )

    # Domain allowlist (browser embeds only — no-op for empty list,
    # blocks missing-Origin requests when allowlist IS configured)
    assert_origin_allowed(request, bot.get("allowed_domains") or [])

    # Rate limit: per-IP and per-bot (Mongo-backed, multi-pod safe)
    await enforce_rate_limit(
        db,
        request,
        bot_id=bot_id,
        per_ip_limit=int(bot.get("rate_limit_per_minute_ip") or 0),
        per_bot_limit=int(bot.get("rate_limit_per_minute_bot") or 0),
    )
    
    # Get or create conversation
    if conversation_id:
        conversation = await db.chatbot_conversations.find_one({"id": conversation_id})
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        # Create new conversation
        conversation_id = str(uuid.uuid4())
        conversation = {
            "id": conversation_id,
            "bot_id": bot_id,
            "tenant_id": bot["tenant_id"],
            "status": "active",
            "started_at": datetime.now(timezone.utc),
            "messages": [],
            "intent_detected": None,
            "confidence_score": 0.8,
            "handoff_requested": False,
            "csat_score": None,
            "user_metadata": {},
            "tags": []
        }
        await db.chatbot_conversations.insert_one(conversation)

    # ── Phase 6 — Pre-chat form gate (Data Capture pre-chat mode) ─────
    # If enabled and not yet completed, accept submitted prechat_data OR
    # return the form spec to the widget. Conversation creation already
    # happened above so the widget has a stable conversation_id.
    if bot.get("pre_chat_form_enabled") and (bot.get("pre_chat_form_fields") or []):
        already = bool((conversation or {}).get("prechat_completed"))
        # Only fields configured for pre-chat capture gate the conversation.
        pre_chat_fields = [
            f for f in (bot.get("pre_chat_form_fields") or [])
            if (f.get("capture_mode") or "pre_chat") in ("pre_chat", "both")
        ]
        if not already and pre_chat_fields:
            if message.prechat_data:
                import re as _re
                missing: List[str] = []
                invalid: List[str] = []
                for f in pre_chat_fields:
                    name = f.get("name")
                    val = (message.prechat_data or {}).get(name)
                    if f.get("required") and not val:
                        missing.append(name)
                        continue
                    rx = f.get("validation")
                    if val and rx:
                        try:
                            if not _re.match(rx, str(val)):
                                invalid.append(name)
                        except _re.error:
                            pass  # ignore broken regex from authoring
                if missing or invalid:
                    return ChatResponse(
                        conversation_id=conversation_id,
                        message=("Please fill all required fields." if missing
                                 else "Some fields don't match the expected format."),
                        requires_prechat=True,
                        prechat_fields=pre_chat_fields,
                        metadata={"missing_required": missing, "invalid": invalid},
                    )
                merged = {**(conversation.get("collected_data") or {}),
                          **(message.prechat_data or {})}
                await db.chatbot_conversations.update_one(
                    {"id": conversation_id},
                    {"$set": {
                        "collected_data": merged,
                        "prechat_completed": True,
                        "prechat_completed_at": datetime.now(timezone.utc),
                    }},
                )
                conversation["collected_data"] = merged
                conversation["prechat_completed"] = True
                # Fall through to the chat path with .content as first message
            else:
                return ChatResponse(
                    conversation_id=conversation_id,
                    message=bot.get("welcome_message") or "Welcome! Tell us a bit about yourself.",
                    requires_prechat=True,
                    prechat_fields=pre_chat_fields,
                )

    # Add user message
    user_msg = {
        "id": str(uuid.uuid4()),
        "role": "user",
        "content": message.content,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    await db.chatbot_conversations.update_one(
        {"id": conversation_id},
        {"$push": {"messages": user_msg}}
    )

    # ── Phase 6 — resume an active flow_state BEFORE intent re-classification.
    # Multi-turn flows would otherwise stall because bare replies (e.g. an
    # email or order number) rarely re-match the originating intent's phrases.
    conversation = await db.chatbot_conversations.find_one({"id": conversation_id})
    active_flow_state = conversation.get("flow_state")
    if active_flow_state and active_flow_state.get("intent_id"):
        from ..services.flow_executor_service import start_or_resume_flow
        pinned = next(
            (it for it in (bot.get("intents") or [])
             if it.get("id") == active_flow_state["intent_id"]),
            None,
        )
        if pinned:
            outcome = await start_or_resume_flow(
                db, bot=bot, conversation=conversation,
                intent=pinned, user_message=message.content,
            )
            flow_msg = outcome.get("message")
            if flow_msg:
                bot_msg = {
                    "id": str(uuid.uuid4()),
                    "role": "bot",
                    "content": flow_msg,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await db.chatbot_conversations.update_one(
                    {"id": conversation_id},
                    {"$push": {"messages": bot_msg},
                     "$set": {"last_message_at": datetime.now(timezone.utc)}},
                )
                return ChatResponse(
                    conversation_id=conversation_id,
                    message=flow_msg,
                    intent_detected=pinned.get("name"),
                    confidence_score=None,
                    requires_handoff=bool(outcome.get("requires_handoff")),
                    metadata={"flow": outcome.get("metadata") or {}, "resumed": True},
                )

    # Phase 4 — If a form is mid-collection, that path takes priority over
    # the intent classifier. We slot-fill, persist, and short-circuit any
    # AI generation for this turn.
    conversation = await db.chatbot_conversations.find_one({"id": conversation_id})
    cur_form_state = conversation.get("current_form_state")
    if cur_form_state:
        from ..services.form_collection_service import advance_form
        from ..services.action_executor_service import execute_action

        skill = await db.chatbot_skills.find_one({
            "id": cur_form_state.get("skill_id"),
            "tenant_id": bot["tenant_id"], "bot_id": bot_id,
        }, {"_id": 0})
        if skill:
            outcome = await advance_form(
                db,
                conversation_id=conversation_id,
                tenant_id=bot["tenant_id"],
                user_input=message.content,
                skill=skill,
                current_state=cur_form_state,
            )
            bot_response = outcome["prompt"]

            # On completion, optionally fire post_action
            if outcome["mode"] == "completed":
                post_action_id = outcome.get("post_action_id")
                if post_action_id:
                    action_doc = await db.chatbot_actions.find_one({
                        "id": post_action_id,
                        "tenant_id": bot["tenant_id"], "bot_id": bot_id,
                    }, {"_id": 0})
                    if action_doc:
                        action_outcome = await execute_action(
                            db, action=action_doc,
                            tenant_id=bot["tenant_id"], bot_id=bot_id,
                            conversation_id=conversation_id,
                            extra_payload=outcome.get("collected") or {},
                        )
                        await db.chatbot_conversations.update_one(
                            {"id": conversation_id},
                            {"$push": {"action_history": {
                                "action_id": post_action_id,
                                "success": action_outcome.get("success"),
                                "status": action_outcome.get("status"),
                                "summary": action_outcome.get("response_summary"),
                                "fired_at": datetime.now(timezone.utc),
                            }}},
                        )

            bot_msg = {
                "id": str(uuid.uuid4()),
                "role": "bot",
                "content": bot_response,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await db.chatbot_conversations.update_one(
                {"id": conversation_id},
                {"$push": {"messages": bot_msg},
                 "$set": {"last_message_at": datetime.now(timezone.utc)}},
            )
            return ChatResponse(
                conversation_id=conversation_id,
                message=bot_response,
                intent_detected=None,
                confidence_score=None,
                requires_handoff=False,
                metadata={"form_mode": outcome["mode"]},
            )

    # Generate AI response using Gemini with Knowledge Retrieval (RAG)
    try:
        if not GEMINI_API_KEY:
            raise Exception("Gemini API key not configured")
        
        # Build conversation context
        messages = conversation.get("messages", [])
        
        # **RETRIEVE RELEVANT KNOWLEDGE — semantic-first, keyword fallback**
        from ..services.semantic_retrieval_service import semantic_retrieve

        relevant_knowledge = None
        # Phase 6 — per-intent knowledge source filter (set after intent
        # is matched below). For pre-match retrieval we use all sources.
        try:
            relevant_knowledge = await semantic_retrieve(
                db,
                tenant_id=bot["tenant_id"],
                bot_id=bot_id,
                query=message.content,
                top_k=4,
            )
        except Exception as _e:
            relevant_knowledge = None  # fallback below

        if not relevant_knowledge:
            # Fallback: legacy keyword/Gemini-FAQ retrieval (kept intact)
            relevant_knowledge = await knowledge_service.retrieve_relevant_knowledge(
                bot_id=bot_id,
                user_query=message.content,
                max_sources=3,
            )
        
        # Create context from bot knowledge and recent messages
        context_parts = [
            f"You are {bot['name']}, a helpful assistant.",
            f"Description: {bot.get('description', '')}"
        ]
        
        # **ADD KNOWLEDGE SOURCES CONTEXT (RAG)**
        if relevant_knowledge:
            context_parts.append("\n=== KNOWLEDGE BASE ===")
            context_parts.append("Use the following information to answer the user's question accurately:")
            for idx, knowledge in enumerate(relevant_knowledge, 1):
                context_parts.append(f"\nSource {idx} ({knowledge['source_name']} - {knowledge['source_type']}):")
                context_parts.append(knowledge['content'])
            context_parts.append("\n=== END KNOWLEDGE BASE ===")
            context_parts.append("\nIMPORTANT: Base your answer primarily on the knowledge base above. Be specific and cite information from these sources.")
        
        # Phase 3 — Embedding-based intent classifier + skill/action dispatch
        from ..services.intent_classifier_service import classify_intent
        from ..services.action_executor_service import execute_action

        intents = bot.get("intents", []) or []
        matched_intent, intent_confidence = await classify_intent(
            message.content, intents,
        )

        # Track classification on the conversation for analytics
        if matched_intent:
            await db.chatbot_conversations.update_one(
                {"id": conversation_id},
                {"$set": {
                    "intent_detected": matched_intent.get("name"),
                    "confidence_score": intent_confidence,
                }},
            )

        # Phase 6 — re-retrieve with per-intent source filter when set
        if matched_intent and matched_intent.get("allowed_source_ids"):
            try:
                refined = await semantic_retrieve(
                    db,
                    tenant_id=bot["tenant_id"], bot_id=bot_id,
                    query=message.content, top_k=4,
                    allowed_source_ids=matched_intent.get("allowed_source_ids"),
                )
                if refined:
                    relevant_knowledge = refined
            except Exception:
                pass

        # ── Phase 6 — flow-based execution takes priority when defined.
        flow_def = (matched_intent or {}).get("flow_definition") or {}
        if matched_intent and (flow_def.get("nodes") or []):
            from ..services.flow_executor_service import start_or_resume_flow
            # Reload conversation (intent detection persisted state)
            conv_for_flow = await db.chatbot_conversations.find_one({"id": conversation_id})
            outcome = await start_or_resume_flow(
                db, bot=bot, conversation=conv_for_flow,
                intent=matched_intent, user_message=message.content,
            )
            flow_msg = outcome.get("message")
            if flow_msg:
                bot_msg = {
                    "id": str(uuid.uuid4()),
                    "role": "bot",
                    "content": flow_msg,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await db.chatbot_conversations.update_one(
                    {"id": conversation_id},
                    {"$push": {"messages": bot_msg},
                     "$set": {"last_message_at": datetime.now(timezone.utc)}},
                )
                return ChatResponse(
                    conversation_id=conversation_id,
                    message=flow_msg,
                    intent_detected=matched_intent.get("name"),
                    confidence_score=intent_confidence,
                    requires_handoff=bool(outcome.get("requires_handoff")),
                    metadata={"flow": outcome.get("metadata") or {}},
                )
            # Flow returned with no message (silent advance) — fall through
            # to the legacy LLM response so the user always gets feedback.

        # Resolve route. Default = knowledge_answer (no override).
        route_type = (matched_intent or {}).get("route_type") or "knowledge_answer"
        action_outcome = None

        # ── ESCALATE: real handoff workflow (Phase 4)
        if matched_intent and route_type == "escalate":
            from ..services.handoff_service import create_handoff_event, LIVE
            handoff_cfg = (matched_intent.get("response_config") or {})
            handoff_type = handoff_cfg.get("handoff_type") or LIVE
            event = await create_handoff_event(
                db,
                tenant_id=bot["tenant_id"],
                bot_id=bot_id,
                conversation_id=conversation_id,
                handoff_type=handoff_type,
                intent_detected=matched_intent.get("name"),
                priority=handoff_cfg.get("priority") or "normal",
                reason=handoff_cfg.get("reason"),
            )
            scripted = (
                handoff_cfg.get("scripted_response")
                or "I'll connect you with a human agent. Please hold."
            )
            context_parts.append(
                f"\nDetected Intent: {matched_intent.get('name')} "
                f"(escalate / {handoff_type} / event_id={event.get('id')[:8]})"
            )
            context_parts.append(f"Use this response: {scripted}")

        # ── RUN_ACTION: dispatch a configured action by id from intent.response_config.action_id
        elif matched_intent and route_type == "run_action":
            action_id = (matched_intent.get("response_config") or {}).get("action_id")
            if action_id:
                action_doc = await db.chatbot_actions.find_one({
                    "id": action_id,
                    "tenant_id": bot["tenant_id"],
                    "bot_id": bot_id,
                }, {"_id": 0})
                if action_doc:
                    # CRM actions need form-collected data — merge it in.
                    extra_payload = {"user_message": message.content}
                    extra_payload.update(conversation.get("collected_data") or {})
                    action_outcome = await execute_action(
                        db,
                        action=action_doc,
                        tenant_id=bot["tenant_id"],
                        bot_id=bot_id,
                        conversation_id=conversation_id,
                        extra_payload=extra_payload,
                    )
                    await db.chatbot_conversations.update_one(
                        {"id": conversation_id},
                        {"$push": {"action_history": {
                            "action_id": action_id,
                            "success": action_outcome.get("success"),
                            "status": action_outcome.get("status"),
                            "summary": action_outcome.get("response_summary"),
                            "fired_at": datetime.now(timezone.utc),
                        }}},
                    )
                    context_parts.append(
                        f"\nDetected Intent: {matched_intent.get('name')} (run_action)"
                    )
                    context_parts.append(
                        f"Action result: {action_outcome.get('response_summary')} "
                        f"(success={action_outcome.get('success')})"
                    )
                    context_parts.append(
                        "Briefly confirm to the user that the requested action was "
                        "performed (or apologise if it failed) and answer naturally."
                    )

        # ── COLLECT_DATA: kick off a form collection skill (Phase 4)
        elif matched_intent and route_type == "collect_data":
            from ..services.form_collection_service import start_form
            skill_id = (
                matched_intent.get("skill_id")
                or (matched_intent.get("response_config") or {}).get("skill_id")
            )
            skill = None
            if skill_id:
                skill = await db.chatbot_skills.find_one({
                    "id": skill_id, "tenant_id": bot["tenant_id"], "bot_id": bot_id,
                }, {"_id": 0})
            if skill and skill.get("skill_type") == "form_collection":
                first_prompt = await start_form(
                    db, conversation_id=conversation_id,
                    tenant_id=bot["tenant_id"],
                    intent=matched_intent, skill=skill,
                )
                bot_msg = {
                    "id": str(uuid.uuid4()),
                    "role": "bot",
                    "content": first_prompt,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await db.chatbot_conversations.update_one(
                    {"id": conversation_id},
                    {"$push": {"messages": bot_msg},
                     "$set": {"last_message_at": datetime.now(timezone.utc)}},
                )
                return ChatResponse(
                    conversation_id=conversation_id,
                    message=first_prompt,
                    intent_detected=matched_intent.get("name"),
                    confidence_score=intent_confidence,
                    requires_handoff=False,
                    metadata={"form_mode": "collecting"},
                )
            # No skill wired — fall through to LLM response, surface intent
            context_parts.append(
                f"\nDetected Intent: {matched_intent.get('name')} (collect_data — no skill wired)"
            )

        # ── ASK_FOLLOWUP — Phase 3 placeholder
        elif matched_intent and route_type == "ask_followup":
            scripted = (matched_intent.get("response_config") or {}).get("scripted_response")
            context_parts.append(
                f"\nDetected Intent: {matched_intent.get('name')} (ask_followup)"
            )
            if scripted:
                context_parts.append(f"Use this response: {scripted}")

        # ── KNOWLEDGE_ANSWER (default) — already wired above via semantic retrieval
        elif matched_intent:
            context_parts.append(
                f"\nDetected Intent: {matched_intent.get('name')} (knowledge_answer)"
            )
        
        context_parts.append("\nRecent conversation:")
        
        # Add last 5 messages for context (reduced to focus on knowledge)
        for msg in messages[-5:]:
            role = "User" if msg["role"] == "user" else "Assistant"
            context_parts.append(f"{role}: {msg['content']}")
        
        context_parts.append(f"\nUser: {message.content}")
        context_parts.append("Assistant:")
        
        # Use Gemini to generate response
        model_name = bot.get("model", "gemini-pro")
        # Map old model names to new ones
        if model_name in ["gemini-pro", "gemini-1.5-flash", "gemini-1.5-pro"]:
            model_name = "gemini-2.5-flash"
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(
            "\n".join(context_parts),
            generation_config=genai.types.GenerationConfig(
                temperature=bot.get("temperature", 0.7),
                max_output_tokens=bot.get("max_tokens", 500)
            )
        )
        
        bot_response = response.text
        
    except Exception as e:
        print(f"Error generating AI response: {e}")
        bot_response = bot.get("fallback_message", "I'm having trouble understanding. Could you rephrase that?")
    
    # Add bot message
    bot_msg = {
        "id": str(uuid.uuid4()),
        "role": "assistant",
        "content": bot_response,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    await db.chatbot_conversations.update_one(
        {"id": conversation_id},
        {
            "$push": {"messages": bot_msg},
            "$set": {"last_activity": datetime.now(timezone.utc)}
        }
    )
    
    return ChatResponse(
        message=bot_response,
        conversation_id=conversation_id
    )

    
    return ConversationMetrics(
        total_conversations=total,
        active_conversations=active,
        resolved_count=resolved,
        resolved_percentage=(resolved / total * 100) if total > 0 else 0,
        handoff_count=handoffs,
        handoff_percentage=(handoffs / total * 100) if total > 0 else 0,
        avg_csat=avg_csat,
        avg_duration_seconds=avg_duration,
        top_intents=top_intents,
        failed_queries=failed,
        period_start=period_start,
        period_end=period_end
    )

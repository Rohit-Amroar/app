"""
Chatbot Models
Pydantic models for chatbot manager
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class BotStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    PAUSED = "paused"
    ARCHIVED = "archived"
    # Backward compat: pre-Phase-1 bots were stored as "active". Treat as published.
    ACTIVE = "active"


# Allowed status transitions (Phase 1 spec)
BOT_STATUS_TRANSITIONS = {
    BotStatus.DRAFT: {BotStatus.PUBLISHED, BotStatus.ARCHIVED},
    BotStatus.PUBLISHED: {BotStatus.PAUSED, BotStatus.ARCHIVED},
    BotStatus.PAUSED: {BotStatus.PUBLISHED, BotStatus.ARCHIVED},
    BotStatus.ACTIVE: {BotStatus.PAUSED, BotStatus.ARCHIVED},  # legacy
    BotStatus.ARCHIVED: set(),  # terminal
}


def can_serve_traffic(status_value: str) -> bool:
    """Status values that are allowed to answer public chat requests."""
    return status_value in (BotStatus.PUBLISHED.value, BotStatus.ACTIVE.value)


class BotTone(str, Enum):
    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    CONVERSATIONAL = "conversational"


class ChannelType(str, Enum):
    WEB = "web"
    WHATSAPP = "whatsapp"
    SLACK = "slack"
    TEAMS = "teams"


class KnowledgeSourceType(str, Enum):
    WEBSITE = "website"
    FILE = "file"
    CRM_OBJECT = "crm_object"
    FAQ = "faq"


class ResponseStrategy(str, Enum):
    KNOWLEDGE = "knowledge"
    CRM_ACTION = "crm_action"
    ESCALATE = "escalate"
    COLLECT_DETAILS = "collect_details"


class IntentRouteType(str, Enum):
    """Phase 3 — Where an intent dispatches to."""
    KNOWLEDGE_ANSWER = "knowledge_answer"
    ASK_FOLLOWUP = "ask_followup"
    COLLECT_DATA = "collect_data"
    RUN_ACTION = "run_action"
    ESCALATE = "escalate"


class SkillType(str, Enum):
    KNOWLEDGE = "knowledge"
    CRM_LOOKUP = "crm_lookup"
    FORM_COLLECTION = "form_collection"
    ACTION = "action"
    ESCALATION = "escalation"


class ActionType(str, Enum):
    WEBHOOK = "webhook"
    CREATE_LEAD = "create_lead"
    UPDATE_LEAD = "update_lead"
    CREATE_CONTACT = "create_contact"
    CREATE_TICKET = "create_ticket"
    APPEND_TRANSCRIPT = "append_transcript"


class IdentitySource(str, Enum):
    LEAD = "lead"
    CONTACT = "contact"
    ACCOUNT = "account"


class KnowledgeSource(BaseModel):
    id: str
    type: KnowledgeSourceType
    name: str
    config: Dict[str, Any] = {}
    indexed_at: Optional[datetime] = None
    last_reindexed_at: Optional[datetime] = None
    index_status: str = "pending"  # pending, indexing, indexed, failed
    document_count: int = 0
    chunk_count: int = 0
    last_error: Optional[str] = None


class KnowledgeSourceCreate(BaseModel):
    source_type: KnowledgeSourceType
    name: str
    config: Dict[str, Any] = {}


class Intent(BaseModel):
    id: str
    name: str
    description: Optional[str] = ""
    example_phrases: List[str] = []
    response_strategy: ResponseStrategy = ResponseStrategy.KNOWLEDGE
    response_config: Dict[str, Any] = {}
    confidence_threshold: float = 0.62
    enabled: bool = True
    # Phase 3 — explicit dispatch target
    route_type: IntentRouteType = IntentRouteType.KNOWLEDGE_ANSWER
    # Optional skill mapping (resolved at runtime). Either an inline skill_id
    # referencing chatbot_skills, or empty to fall back to route_type defaults.
    skill_id: Optional[str] = None
    # Cached embeddings of training phrases (regenerated on save)
    phrase_embeddings: Optional[List[List[float]]] = None
    embeddings_indexed_at: Optional[datetime] = None

    # ── Phase 6 (new builder direction) ──────────────────────────────
    # Suggested chip label shown in widget (None = no chip).
    quick_action_label: Optional[str] = None
    # Optional per-intent knowledge source filter. Empty list → use all.
    allowed_source_ids: List[str] = []
    # Flow definition: {nodes: [{id,type,config,next?,branches?}], start_id}
    # If absent or nodes empty, runtime falls back to legacy route_type
    # dispatch (no breaking change).
    flow_definition: Dict[str, Any] = {}


class Channel(BaseModel):
    type: ChannelType
    enabled: bool = False
    config: Dict[str, Any] = {}


class ConversationalField(BaseModel):
    name: str
    label: str
    type: str  # text, email, phone, number, date
    required: bool = True
    validation: Optional[str] = None
    crm_field: Optional[str] = None


class PersonaConfig(BaseModel):
    identity_source: IdentitySource = IdentitySource.CONTACT
    readable_fields: List[str] = []
    identity_detection_fields: List[str] = ["email", "phone"]


class Chatbot(BaseModel):
    id: str
    tenant_id: str
    name: str
    description: Optional[str] = ""
    avatar_url: Optional[str] = None
    tone: BotTone = BotTone.CONVERSATIONAL
    welcome_message: str = "Hello! How can I help you today?"
    fallback_message: str = "I'm not sure I understand. Could you rephrase that?"
    status: BotStatus = BotStatus.DRAFT
    
    # Model Settings
    model: str = "gemini-2.5-flash"
    temperature: float = 0.7
    max_tokens: int = 500
    
    # Persona & Data Context
    persona: PersonaConfig = PersonaConfig()
    
    # Knowledge Sources
    knowledge_sources: List[KnowledgeSource] = []
    
    # Channels
    channels: List[Channel] = []
    
    # Intents
    intents: List[Intent] = []
    
    # Settings
    handoff_config: Dict[str, Any] = {}
    escalation_enabled: bool = False
    daily_summary_email: Optional[str] = None

    # Phase 1 — Public-endpoint security
    allowed_domains: List[str] = []
    rate_limit_per_minute_ip: int = 20
    rate_limit_per_minute_bot: int = 200

    # Phase 5 — Governance
    restricted_topics: List[str] = []
    publish_state: str = "draft"  # draft | pending_review | published
    last_review_requested_at: Optional[datetime] = None
    last_review_decided_at: Optional[datetime] = None
    last_review_decided_by: Optional[str] = None
    last_review_notes: Optional[str] = None
    pre_chat_form_enabled: bool = False
    pre_chat_form_fields: List[Dict[str, Any]] = []

    # ── Phase 6 (new builder direction) ──────────────────────────────
    default_follow_up_message: Optional[str] = "What else can I help you with?"
    greeting_behavior: str = "click_to_open"  # auto_open | click_to_open
    idle_timeout_seconds: int = 600         # 10 min before idle warn
    auto_close_after_seconds: int = 1800    # 30 min before auto-close
    # ── Phase 6 G + H (Embed + Advanced Settings) ────────────────────
    widget_theme: Dict[str, Any] = {}        # {primary_color, position, launcher_label}
    session_timeout_seconds: int = 3600      # widget session validity (1h)
    auto_close_enabled: bool = True
    fallback_behavior: str = "knowledge"     # knowledge | escalate | message
    
    # Metrics
    total_conversations: int = 0
    resolved_count: int = 0
    handoff_count: int = 0
    avg_csat: Optional[float] = None
    last_activity: Optional[datetime] = None
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str
    updated_by: str


class ChatbotCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    avatar_url: Optional[str] = None
    tone: BotTone = BotTone.CONVERSATIONAL
    welcome_message: str = "Hello! How can I help you today?"
    fallback_message: str = "I'm not sure I understand. Could you rephrase that?"
    model: str = "gemini-2.5-flash"
    temperature: float = 0.7
    max_tokens: int = 500


class ChatbotUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    avatar_url: Optional[str] = None
    tone: Optional[BotTone] = None
    welcome_message: Optional[str] = None
    fallback_message: Optional[str] = None
    status: Optional[BotStatus] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    persona: Optional[PersonaConfig] = None
    knowledge_sources: Optional[List[KnowledgeSource]] = None
    channels: Optional[List[Channel]] = None
    intents: Optional[List[Intent]] = None
    handoff_config: Optional[Dict[str, Any]] = None
    escalation_enabled: Optional[bool] = None
    daily_summary_email: Optional[str] = None
    allowed_domains: Optional[List[str]] = None
    rate_limit_per_minute_ip: Optional[int] = None
    rate_limit_per_minute_bot: Optional[int] = None
    restricted_topics: Optional[List[str]] = None
    pre_chat_form_enabled: Optional[bool] = None
    pre_chat_form_fields: Optional[List[Dict[str, Any]]] = None
    default_follow_up_message: Optional[str] = None
    greeting_behavior: Optional[str] = None
    idle_timeout_seconds: Optional[int] = None
    auto_close_after_seconds: Optional[int] = None
    widget_theme: Optional[Dict[str, Any]] = None
    session_timeout_seconds: Optional[int] = None
    auto_close_enabled: Optional[bool] = None
    fallback_behavior: Optional[str] = None

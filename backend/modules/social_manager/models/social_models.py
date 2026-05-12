"""Pydantic models — Social Manager."""
from __future__ import annotations
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class SocialConnection(BaseModel):
    id: str
    provider: str  # meta | google | linkedin | tiktok | x
    account_name: str
    handle: Optional[str] = None
    avatar_url: Optional[str] = None
    status: str = "connected"  # connected | needs_reauth | error | syncing
    last_sync_at: Optional[datetime] = None
    profiles: List[Dict[str, Any]] = Field(default_factory=list)
    scopes: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None


class SocialPost(BaseModel):
    id: str
    title: str
    body: str
    platforms: List[str]
    status: str  # draft | scheduled | published | failed | needs_approval
    scheduled_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    author: str
    media: List[Dict[str, Any]] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    approval_status: Optional[str] = None
    campaign_id: Optional[str] = None


class SocialComment(BaseModel):
    id: str
    post_id: str
    platform: str
    author: str
    avatar_url: Optional[str] = None
    body: str
    sentiment: str  # positive | neutral | negative
    received_at: datetime
    status: str  # new | replied | archived
    reply: Optional[str] = None


class AdCampaign(BaseModel):
    id: str
    name: str
    platform: str
    objective: str
    status: str  # active | paused | draft | completed
    budget_total: float
    spent: float
    impressions: int
    clicks: int
    ctr: float
    cpc: float
    conversions: int
    roas: float
    start_date: datetime
    end_date: Optional[datetime] = None


class AdGroup(BaseModel):
    id: str
    campaign_id: str
    name: str
    status: str
    impressions: int
    clicks: int
    spent: float
    cpc: float


class Ad(BaseModel):
    id: str
    ad_group_id: str
    name: str
    creative_id: str
    status: str
    impressions: int
    clicks: int
    ctr: float
    conversions: int


class Creative(BaseModel):
    id: str
    name: str
    type: str  # image | video | carousel
    thumbnail_url: str
    duration_secs: Optional[int] = None


class Audience(BaseModel):
    id: str
    name: str
    size: int
    type: str  # custom | lookalike | saved
    source: str


class AdLead(BaseModel):
    id: str
    campaign_id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    submitted_at: datetime
    quality: str  # qualified | unqualified | new


class AutomationRule(BaseModel):
    id: str
    name: str
    trigger: str
    action: str
    is_active: bool
    last_run_at: Optional[datetime] = None
    executions: int = 0


class MediaAsset(BaseModel):
    id: str
    name: str
    type: str  # image | video
    url: str
    size_kb: int
    uploaded_at: datetime
    uploaded_by: str
    tags: List[str] = Field(default_factory=list)

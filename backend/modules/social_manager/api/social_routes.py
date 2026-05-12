"""Cluvik Social Manager API — isolated routes prefixed with /api/social.

All endpoints currently return mock data. Replace the service-layer calls
with real DB / connector queries when wiring up production.
"""
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query

from modules.users.api.dependencies import get_current_user
from fastapi import Depends

from modules.social_manager.services import mock_data_service as M

router = APIRouter(prefix="/api/social", tags=["Social Manager"])


# ---------------------------------------------------------------------------
# Health / Home Dashboard
# ---------------------------------------------------------------------------
@router.get("/home")
async def get_home(_user=Depends(get_current_user)):
    return M.home_dashboard()


# ---------------------------------------------------------------------------
# CONNECTIONS
# ---------------------------------------------------------------------------
@router.get("/connections")
async def list_connections(_user=Depends(get_current_user)):
    return {
        "connections": M.CONNECTIONS,
        "providers": M.PROVIDER_CATALOG,
    }


@router.post("/connections/{provider}/connect")
async def mock_connect(provider: str, _user=Depends(get_current_user)):
    """Mock OAuth flow — pretends to connect and returns a fresh row."""
    catalog = {p["key"]: p for p in M.PROVIDER_CATALOG}
    if provider not in catalog:
        raise HTTPException(status_code=400, detail="Unknown provider")
    return {
        "ok": True,
        "auth_url": f"https://oauth.{provider}.com/mock-redirect?demo=1",
        "message": f"Mock OAuth — pretend the user just authorised {catalog[provider]['name']}.",
    }


@router.post("/connections/{connection_id}/disconnect")
async def mock_disconnect(connection_id: str, _user=Depends(get_current_user)):
    found = next((c for c in M.CONNECTIONS if c["id"] == connection_id), None)
    if not found:
        raise HTTPException(status_code=404, detail="Connection not found")
    return {"ok": True, "id": connection_id, "message": "Disconnected (mock)."}


@router.post("/connections/{connection_id}/sync")
async def trigger_sync(connection_id: str, _user=Depends(get_current_user)):
    found = next((c for c in M.CONNECTIONS if c["id"] == connection_id), None)
    if not found:
        raise HTTPException(status_code=404, detail="Connection not found")
    found["status"] = "connected"
    found["last_sync_at"] = datetime.now(timezone.utc).isoformat()
    return {"ok": True, "connection": found}


# ---------------------------------------------------------------------------
# POSTS
# ---------------------------------------------------------------------------
@router.get("/posts")
async def list_posts(
    status: Optional[str] = None,
    platform: Optional[str] = None,
    q: Optional[str] = None,
    _user=Depends(get_current_user),
):
    items = M.POSTS
    if status:
        items = [p for p in items if p["status"] == status]
    if platform:
        items = [p for p in items if platform in p["platforms"]]
    if q:
        ql = q.lower()
        items = [p for p in items if ql in p["title"].lower() or ql in p["body"].lower()]
    return {"items": items, "total": len(items)}


@router.post("/posts")
async def create_post(payload: dict, _user=Depends(get_current_user)):
    new_id = f"post_{len(M.POSTS)+1:03d}"
    payload["id"] = new_id
    payload.setdefault("status", "draft")
    payload.setdefault("author", _user.full_name if hasattr(_user, "full_name") else "You")
    payload.setdefault("metrics", {"impressions": 0, "engagements": 0, "clicks": 0, "comments": 0})
    M.POSTS.insert(0, payload)
    return {"ok": True, "post": payload}


@router.get("/calendar")
async def calendar(start: Optional[str] = None, end: Optional[str] = None, _user=Depends(get_current_user)):
    return {"items": M.POSTS, "range": {"start": start, "end": end}}


# ---------------------------------------------------------------------------
# INBOX / COMMENTS
# ---------------------------------------------------------------------------
@router.get("/inbox")
async def list_inbox(
    status: Optional[str] = None,
    sentiment: Optional[str] = None,
    _user=Depends(get_current_user),
):
    items = M.COMMENTS
    if status:
        items = [c for c in items if c["status"] == status]
    if sentiment:
        items = [c for c in items if c["sentiment"] == sentiment]
    return {"items": items, "total": len(items)}


# ---------------------------------------------------------------------------
# ADS
# ---------------------------------------------------------------------------
@router.get("/ads/overview")
async def ads_overview(_user=Depends(get_current_user)):
    return M.paid_overview()


@router.get("/ads/campaigns")
async def list_campaigns(_user=Depends(get_current_user)):
    return {"items": M.CAMPAIGNS, "total": len(M.CAMPAIGNS)}


@router.get("/ads/ad-groups")
async def list_ad_groups(campaign_id: Optional[str] = None, _user=Depends(get_current_user)):
    items = M.AD_GROUPS
    if campaign_id:
        items = [g for g in items if g["campaign_id"] == campaign_id]
    return {"items": items, "total": len(items)}


@router.get("/ads/ads")
async def list_ads(_user=Depends(get_current_user)):
    return {"items": M.ADS, "total": len(M.ADS)}


@router.get("/ads/creatives")
async def list_creatives(_user=Depends(get_current_user)):
    return {"items": M.CREATIVES, "total": len(M.CREATIVES)}


@router.get("/ads/audiences")
async def list_audiences(_user=Depends(get_current_user)):
    return {"items": M.AUDIENCES, "total": len(M.AUDIENCES)}


@router.get("/ads/leads")
async def list_ad_leads(_user=Depends(get_current_user)):
    return {"items": M.AD_LEADS, "total": len(M.AD_LEADS)}


@router.get("/ads/rules")
async def list_rules(_user=Depends(get_current_user)):
    return {"items": M.RULES, "total": len(M.RULES)}


# ---------------------------------------------------------------------------
# ANALYTICS
# ---------------------------------------------------------------------------
@router.get("/analytics/organic")
async def analytics_organic(_user=Depends(get_current_user)):
    return M.organic_overview()


@router.get("/analytics/paid")
async def analytics_paid(_user=Depends(get_current_user)):
    return M.paid_overview()


@router.get("/analytics/platforms")
async def analytics_platforms(_user=Depends(get_current_user)):
    return M.platform_comparison()


@router.get("/analytics/sentiment")
async def analytics_sentiment(_user=Depends(get_current_user)):
    return M.sentiment_distribution()


@router.get("/analytics/engagement")
async def analytics_engagement(_user=Depends(get_current_user)):
    return M.engagement_breakdown()


@router.get("/analytics/content")
async def analytics_content(_user=Depends(get_current_user)):
    return {"items": M.content_performance()}


@router.get("/analytics/attribution")
async def analytics_attribution(_user=Depends(get_current_user)):
    return M.lead_attribution()


# ---------------------------------------------------------------------------
# REPORTS / DASHBOARDS / APPROVALS / AUTOMATIONS / MEDIA / LEADS / SETTINGS
# ---------------------------------------------------------------------------
@router.get("/reports")
async def list_reports(_user=Depends(get_current_user)):
    return {"items": M.REPORTS, "total": len(M.REPORTS)}


@router.get("/dashboards")
async def list_dashboards(_user=Depends(get_current_user)):
    return {"items": M.DASHBOARDS, "total": len(M.DASHBOARDS)}


@router.get("/approvals")
async def list_approvals(_user=Depends(get_current_user)):
    items = [p for p in M.POSTS if p["status"] == "needs_approval"]
    return {"items": items, "total": len(items)}


@router.get("/automations")
async def list_automations(_user=Depends(get_current_user)):
    return {"items": M.AUTOMATIONS, "total": len(M.AUTOMATIONS)}


@router.get("/media")
async def list_media(_user=Depends(get_current_user)):
    return {"items": M.MEDIA, "total": len(M.MEDIA)}


@router.get("/leads")
async def list_social_leads(_user=Depends(get_current_user)):
    return {"items": M.SOCIAL_LEADS, "total": len(M.SOCIAL_LEADS)}


@router.get("/settings")
async def get_settings(_user=Depends(get_current_user)):
    return {
        "default_timezone": "Asia/Kolkata",
        "approval_required_for_paid": True,
        "auto_publish_window_minutes": 5,
        "default_signature": " — Cluvik CRM",
        "ai_assist_enabled": True,
        "active_connections": sum(1 for c in M.CONNECTIONS if c["status"] == "connected"),
    }


@router.get("/trends")
async def list_trends(_user=Depends(get_current_user)):
    return {
        "items": [
            {"id": "trend_001", "label": "#AICRM",         "volume": 124_300, "growth_pct": 38.2, "platforms": ["x", "linkedin"]},
            {"id": "trend_002", "label": "Salesforce vs.",  "volume":  92_100, "growth_pct": 12.4, "platforms": ["linkedin"]},
            {"id": "trend_003", "label": "SaaS layoffs",    "volume":  74_900, "growth_pct": -8.7, "platforms": ["x"]},
            {"id": "trend_004", "label": "ProductHunt #1",  "volume":  42_300, "growth_pct": 22.1, "platforms": ["x", "instagram"]},
            {"id": "trend_005", "label": "GenAI for sales", "volume":  39_400, "growth_pct": 71.6, "platforms": ["linkedin", "x"]},
            {"id": "trend_006", "label": "RevOps stack",    "volume":  28_900, "growth_pct":  4.2, "platforms": ["linkedin"]},
        ]
    }

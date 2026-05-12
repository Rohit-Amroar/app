"""Seeded in-memory mock data for the Social Manager MVP.

Production note: replace this layer with real-DB queries against the
`social_*` collections + a connector layer that pulls from each
provider's API. The route surface stays the same.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import random
from typing import List, Dict, Any

random.seed(2026)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# CONNECTIONS
# ---------------------------------------------------------------------------
CONNECTIONS: List[Dict[str, Any]] = [
    {
        "id": "conn_meta_1",
        "provider": "meta",
        "account_name": "Cluvik CRM Business",
        "handle": "@cluvik.crm",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=Cluvik",
        "status": "connected",
        "last_sync_at": (_now() - timedelta(minutes=8)).isoformat(),
        "profiles": [
            {"id": "fb_page_1", "type": "facebook_page", "name": "Cluvik CRM"},
            {"id": "ig_biz_1",  "type": "instagram_business", "name": "@cluvik.crm"},
        ],
        "scopes": ["pages_manage_posts", "pages_read_engagement", "instagram_basic", "ads_management"],
        "expires_at": (_now() + timedelta(days=58)).isoformat(),
    },
    {
        "id": "conn_google_1",
        "provider": "google",
        "account_name": "Cluvik Ads Workspace",
        "handle": "ads@cluvik.com",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=Google",
        "status": "connected",
        "last_sync_at": (_now() - timedelta(minutes=22)).isoformat(),
        "profiles": [
            {"id": "yt_ch_1", "type": "youtube_channel", "name": "Cluvik CRM Official"},
            {"id": "g_ads_1", "type": "google_ads_account", "name": "MCC – Cluvik 4421-882-3104"},
        ],
        "scopes": ["youtube.readonly", "adwords"],
        "expires_at": (_now() + timedelta(days=44)).isoformat(),
    },
    {
        "id": "conn_linkedin_1",
        "provider": "linkedin",
        "account_name": "Cluvik Technologies",
        "handle": "@cluvik-technologies",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=LinkedIn",
        "status": "needs_reauth",
        "last_sync_at": (_now() - timedelta(hours=18)).isoformat(),
        "profiles": [
            {"id": "li_company_1", "type": "linkedin_company", "name": "Cluvik Technologies"},
        ],
        "scopes": ["w_organization_social", "r_organization_social"],
        "expires_at": (_now() - timedelta(days=2)).isoformat(),
    },
    {
        "id": "conn_tiktok_1",
        "provider": "tiktok",
        "account_name": "Cluvik Creator",
        "handle": "@cluvik",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=TikTok",
        "status": "connected",
        "last_sync_at": (_now() - timedelta(minutes=4)).isoformat(),
        "profiles": [
            {"id": "tt_acc_1", "type": "tiktok_business", "name": "@cluvik"},
        ],
        "scopes": ["video.publish", "video.list", "user.info.basic"],
        "expires_at": (_now() + timedelta(days=30)).isoformat(),
    },
    {
        "id": "conn_x_1",
        "provider": "x",
        "account_name": "Cluvik CRM",
        "handle": "@cluvikcrm",
        "avatar_url": "https://api.dicebear.com/7.x/initials/svg?seed=X",
        "status": "connected",
        "last_sync_at": (_now() - timedelta(minutes=15)).isoformat(),
        "profiles": [
            {"id": "x_acc_1", "type": "x_business", "name": "@cluvikcrm"},
        ],
        "scopes": ["tweet.read", "tweet.write", "users.read"],
        "expires_at": (_now() + timedelta(days=21)).isoformat(),
    },
]

PROVIDER_CATALOG: List[Dict[str, Any]] = [
    {"key": "meta",     "name": "Meta",     "subtext": "Facebook + Instagram",     "color": "#1877F2"},
    {"key": "google",   "name": "Google",   "subtext": "YouTube + Google Ads",     "color": "#EA4335"},
    {"key": "linkedin", "name": "LinkedIn", "subtext": "Company pages",            "color": "#0A66C2"},
    {"key": "tiktok",   "name": "TikTok",   "subtext": "Business accounts",        "color": "#010101"},
    {"key": "x",        "name": "X",        "subtext": "Twitter / X Business",     "color": "#000000"},
]


# ---------------------------------------------------------------------------
# POSTS (calendar / publishing queue / approvals)
# ---------------------------------------------------------------------------
_AUTHORS = ["Aarav Rao", "Neha Kapoor", "Vikram Singh", "Priya Iyer", "Meera Joshi"]
_PLATFORMS = ["facebook", "instagram", "linkedin", "tiktok", "x", "youtube"]
_STATUSES = ["scheduled", "published", "draft", "needs_approval", "failed"]
_CAMPAIGNS = ["camp_001", "camp_002", "camp_003", None, None]

def _gen_posts(n=40) -> List[Dict[str, Any]]:
    posts = []
    titles = [
        "Q1 product launch teaser",
        "Customer story — TechMart wins",
        "How AI is reshaping pipelines",
        "Hiring: Senior Frontend Engineer",
        "Webinar — Sales analytics 101",
        "5 reasons CRM matters in 2026",
        "Behind the scenes — engineering",
        "Year in review",
        "Industry report: SaaS spend",
        "New feature: AI summaries",
    ]
    for i in range(n):
        offset = random.randint(-5, 12)
        sched = _now() + timedelta(days=offset, hours=random.randint(0, 23))
        status = random.choice(_STATUSES)
        platforms = random.sample(_PLATFORMS, k=random.randint(1, 3))
        posts.append({
            "id": f"post_{i:03d}",
            "title": random.choice(titles),
            "body": "Sneak peek — our biggest release this year drops next week. Stay tuned for AI-powered insights, faster pipelines and a brand-new automations engine.",
            "platforms": platforms,
            "status": status,
            "scheduled_at": sched.isoformat(),
            "published_at": sched.isoformat() if status == "published" else None,
            "author": random.choice(_AUTHORS),
            "media": [{"type": "image", "url": f"https://picsum.photos/seed/sm{i}/600/400"}],
            "tags": random.sample(["#launch", "#ai", "#sales", "#growth", "#hiring", "#crm"], k=2),
            "metrics": {
                "impressions": random.randint(800, 50000),
                "engagements": random.randint(20, 4200),
                "clicks": random.randint(5, 1800),
                "comments": random.randint(0, 120),
            },
            "approval_status": random.choice(["pending", "approved", "rejected"]) if status == "needs_approval" else None,
            "campaign_id": random.choice(_CAMPAIGNS),
        })
    return posts

POSTS = _gen_posts()


# ---------------------------------------------------------------------------
# INBOX / COMMENTS
# ---------------------------------------------------------------------------
_INBOX_AUTHORS = ["Riya M.", "Karan P.", "Sneha A.", "Rohan B.", "Ananya G.", "Vivek S."]
_COMMENT_BODIES = [
    "Looks awesome — when does it ship?",
    "I love this 🔥",
    "Disappointed with the pricing change.",
    "Can you DM me a demo link?",
    "Best CRM tool I've used so far.",
    "How do you compare to HubSpot?",
    "Not impressed with the new UI.",
    "Where's the integration with Slack?",
]
def _gen_inbox(n=24):
    items = []
    for i in range(n):
        sent_map = {"positive": ["love", "awesome", "best"], "negative": ["disappointed", "not impressed"]}
        body = random.choice(_COMMENT_BODIES)
        sentiment = "positive" if any(w in body.lower() for w in sent_map["positive"]) else "negative" if any(w in body.lower() for w in sent_map["negative"]) else "neutral"
        items.append({
            "id": f"cmt_{i:03d}",
            "post_id": f"post_{random.randint(0, 39):03d}",
            "platform": random.choice(_PLATFORMS),
            "author": random.choice(_INBOX_AUTHORS),
            "avatar_url": f"https://api.dicebear.com/7.x/personas/svg?seed=inbox{i}",
            "body": body,
            "sentiment": sentiment,
            "received_at": (_now() - timedelta(hours=random.randint(0, 96))).isoformat(),
            "status": random.choice(["new", "replied", "archived"]),
            "reply": "Thanks for reaching out! DMing now." if random.random() > 0.6 else None,
        })
    return items

COMMENTS = _gen_inbox()


# ---------------------------------------------------------------------------
# ADS (Campaigns / Ad Groups / Ads / Creatives / Audiences / Leads / Rules)
# ---------------------------------------------------------------------------
_AD_OBJECTIVES = ["Conversions", "Lead generation", "Traffic", "Brand awareness", "Engagement", "Reach"]
def _gen_campaigns(n=8):
    out = []
    for i in range(n):
        budget = random.choice([5000, 12000, 25000, 50000])
        spent = round(budget * random.uniform(0.2, 0.85), 2)
        impressions = random.randint(120000, 2_400_000)
        clicks = int(impressions * random.uniform(0.005, 0.04))
        cpc = round(spent / max(clicks, 1), 2)
        conv = int(clicks * random.uniform(0.02, 0.18))
        roas = round((conv * random.uniform(900, 3500)) / max(spent, 1), 2)
        out.append({
            "id": f"camp_{i+1:03d}",
            "name": random.choice([
                "Black Friday acquisition", "Q1 awareness push", "Mid-funnel retargeting",
                "Lookalike SMB sales", "Webinar lead-gen", "Enterprise outbound",
                "Brand storytelling", "Product launch — Phase 2",
            ]),
            "platform": random.choice(["meta", "google", "linkedin", "tiktok"]),
            "objective": random.choice(_AD_OBJECTIVES),
            "status": random.choice(["active", "active", "paused", "draft", "completed"]),
            "budget_total": budget,
            "spent": spent,
            "impressions": impressions,
            "clicks": clicks,
            "ctr": round(clicks / max(impressions, 1) * 100, 2),
            "cpc": cpc,
            "conversions": conv,
            "roas": roas,
            "start_date": (_now() - timedelta(days=random.randint(7, 60))).isoformat(),
            "end_date": (_now() + timedelta(days=random.randint(3, 30))).isoformat() if random.random() > 0.4 else None,
        })
    return out

CAMPAIGNS = _gen_campaigns()


def _gen_ad_groups(n=14):
    out = []
    for i in range(n):
        camp = random.choice(CAMPAIGNS)
        impressions = random.randint(8000, 320_000)
        clicks = int(impressions * random.uniform(0.006, 0.05))
        spent = round(random.uniform(800, 6500), 2)
        out.append({
            "id": f"adg_{i+1:03d}",
            "campaign_id": camp["id"],
            "name": random.choice([
                "USA – tier 1", "EU – tech buyers", "APAC – decision makers",
                "Lookalike 1% – CRM users", "Retargeting 30d", "Mid-market sales leaders",
                "SMB founders", "Customers – upsell",
            ]),
            "status": random.choice(["active", "paused"]),
            "impressions": impressions,
            "clicks": clicks,
            "spent": spent,
            "cpc": round(spent / max(clicks, 1), 2),
        })
    return out

AD_GROUPS = _gen_ad_groups()


def _gen_ads(n=24):
    out = []
    for i in range(n):
        adg = random.choice(AD_GROUPS)
        impressions = random.randint(2000, 80_000)
        clicks = int(impressions * random.uniform(0.008, 0.06))
        out.append({
            "id": f"ad_{i+1:03d}",
            "ad_group_id": adg["id"],
            "name": f"Ad #{i+1:02d} – {random.choice(['Video 30s','Carousel 5x','Image static','Video 15s'])}",
            "creative_id": f"crea_{(i % 12)+1:03d}",
            "status": random.choice(["active", "paused", "rejected"]),
            "impressions": impressions,
            "clicks": clicks,
            "ctr": round(clicks / max(impressions, 1) * 100, 2),
            "conversions": int(clicks * random.uniform(0.02, 0.2)),
        })
    return out

ADS = _gen_ads()


def _gen_creatives(n=12):
    out = []
    for i in range(n):
        out.append({
            "id": f"crea_{i+1:03d}",
            "name": random.choice([
                "Launch teaser v3", "Customer testimonial — TechMart", "Founder voiceover",
                "Animated explainer", "Static social proof", "Carousel features",
            ]),
            "type": random.choice(["image", "video", "carousel"]),
            "thumbnail_url": f"https://picsum.photos/seed/crea{i}/400/300",
            "duration_secs": random.choice([15, 30, 60, None]),
        })
    return out

CREATIVES = _gen_creatives()


AUDIENCES = [
    {"id": "aud_001", "name": "Lookalike – CRM customers 1%", "size": 1_240_000, "type": "lookalike", "source": "CRM customers"},
    {"id": "aud_002", "name": "Website visitors 30d",         "size": 480_000,   "type": "custom",    "source": "Pixel"},
    {"id": "aud_003", "name": "Webinar attendees",             "size": 12_500,    "type": "custom",    "source": "Webinar 2025"},
    {"id": "aud_004", "name": "Decision makers — SaaS",        "size": 920_000,   "type": "saved",     "source": "LinkedIn"},
    {"id": "aud_005", "name": "Engaged Instagram followers",   "size": 78_400,    "type": "custom",    "source": "Instagram engagement"},
    {"id": "aud_006", "name": "Trial signups (no purchase)",   "size": 24_800,    "type": "custom",    "source": "CRM trial list"},
]


def _gen_ad_leads(n=18):
    out = []
    for i in range(n):
        out.append({
            "id": f"lead_{i+1:03d}",
            "campaign_id": random.choice(CAMPAIGNS)["id"],
            "full_name": random.choice([
                "Anjali Mehta", "Rohan Sharma", "Karthik Subramanian", "Ishita Bansal",
                "Devraj Patel", "Naina Kapoor", "Suresh Nair", "Aditi Iyer",
            ]),
            "email": f"lead{i+1}@acme-{random.choice(['corp','labs','tech','solutions'])}.com",
            "phone": f"+91 9{random.randint(100000000, 999999999)}",
            "submitted_at": (_now() - timedelta(hours=random.randint(1, 240))).isoformat(),
            "quality": random.choice(["new", "qualified", "unqualified"]),
        })
    return out

AD_LEADS = _gen_ad_leads()


RULES = [
    {"id": "rule_001", "name": "Pause ads with CPC > ₹150",   "trigger": "Daily check",    "action": "Pause ad",          "is_active": True,  "last_run_at": (_now() - timedelta(hours=2)).isoformat(),  "executions": 41},
    {"id": "rule_002", "name": "Boost ads with ROAS > 3x",    "trigger": "Hourly check",   "action": "Increase budget +15%", "is_active": True,  "last_run_at": (_now() - timedelta(minutes=14)).isoformat(),"executions": 233},
    {"id": "rule_003", "name": "Notify on creative rejection","trigger": "On status change","action": "Send Slack notify", "is_active": True,  "last_run_at": (_now() - timedelta(hours=8)).isoformat(),  "executions": 12},
    {"id": "rule_004", "name": "Auto-reply DM 'Thanks!'",      "trigger": "New DM",         "action": "Send canned reply", "is_active": False, "last_run_at": None,                                       "executions": 0},
]


# ---------------------------------------------------------------------------
# AUTOMATIONS (engagement-side, not paid)
# ---------------------------------------------------------------------------
AUTOMATIONS = [
    {"id": "auto_001", "name": "Sentiment routing — negative → support",  "trigger": "New negative comment",  "action": "Create support ticket",                   "is_active": True,  "last_run_at": (_now() - timedelta(minutes=42)).isoformat(),  "executions": 187},
    {"id": "auto_002", "name": "DM lead-gen — bio click → CRM lead",      "trigger": "Link-in-bio click",     "action": "Create CRM lead",                          "is_active": True,  "last_run_at": (_now() - timedelta(hours=3)).isoformat(),     "executions": 95},
    {"id": "auto_003", "name": "Reply approvals queue",                    "trigger": "New high-reach reply",  "action": "Send to approval queue",                   "is_active": True,  "last_run_at": (_now() - timedelta(minutes=8)).isoformat(),   "executions": 312},
    {"id": "auto_004", "name": "Slack — campaign budget 80% spent",        "trigger": "Budget threshold",      "action": "Slack #marketing-alerts",                  "is_active": False, "last_run_at": None,                                          "executions": 0},
]


# ---------------------------------------------------------------------------
# MEDIA LIBRARY
# ---------------------------------------------------------------------------
def _gen_media(n=24):
    out = []
    for i in range(n):
        kind = random.choice(["image", "image", "image", "video"])
        out.append({
            "id": f"media_{i+1:03d}",
            "name": random.choice([
                "Hero shot — launch", "Founder portrait", "Customer logo wall",
                "Product UI screenshot", "Team photo Q4", "Webinar slide deck",
                "Tutorial clip", "Behind the scenes",
            ]) + f" #{i+1}",
            "type": kind,
            "url": f"https://picsum.photos/seed/media{i}/600/600",
            "size_kb": random.randint(120, 8400),
            "uploaded_at": (_now() - timedelta(days=random.randint(0, 80))).isoformat(),
            "uploaded_by": random.choice(_AUTHORS),
            "tags": random.sample(["brand", "product", "team", "ugc", "campaign", "evergreen"], 2),
        })
    return out

MEDIA = _gen_media()


# ---------------------------------------------------------------------------
# SOCIAL LEADS (from organic + paid)
# ---------------------------------------------------------------------------
def _gen_social_leads(n=22):
    out = []
    for i in range(n):
        out.append({
            "id": f"slead_{i+1:03d}",
            "name": random.choice([
                "Aakash Vohra", "Diya Sharma", "Rohit Sinha", "Sara Nair",
                "Vivaan Rao", "Reema Mathur", "Tarun Pillai", "Aisha Khan",
            ]),
            "email": f"slead{i+1}@startup-{random.choice(['x','y','z','tech'])}.io",
            "source_channel": random.choice(["instagram", "linkedin", "facebook", "tiktok", "x"]),
            "campaign_id": random.choice([c["id"] for c in CAMPAIGNS] + [None, None]),
            "stage": random.choice(["new", "contacted", "qualified", "won", "lost"]),
            "score": random.randint(20, 98),
            "created_at": (_now() - timedelta(hours=random.randint(1, 720))).isoformat(),
        })
    return out

SOCIAL_LEADS = _gen_social_leads()


# ---------------------------------------------------------------------------
# ANALYTICS — pre-rolled summaries and time series
# ---------------------------------------------------------------------------
def _series(days=30, start=2000, vol=600):
    """Return [{date, value}] list with a smooth-ish trend."""
    base = start
    out = []
    for d in range(days):
        base = max(0, base + random.randint(-vol // 4, vol // 2))
        date = (_now() - timedelta(days=days - d)).date().isoformat()
        out.append({"date": date, "value": base})
    return out


def organic_overview():
    return {
        "summary": {
            "followers_total":   { "value": 184_320, "change_pct": 4.2 },
            "engagements":       { "value": 38_910,  "change_pct": 12.7 },
            "impressions":       { "value": 2_140_500, "change_pct": -1.4 },
            "engagement_rate":   { "value": 4.8,   "change_pct": 0.6 },
        },
        "by_platform": [
            {"platform": "instagram", "followers": 78_200, "engagements": 18_400, "engagement_rate": 6.1},
            {"platform": "linkedin",  "followers": 41_100, "engagements":  9_700, "engagement_rate": 4.3},
            {"platform": "facebook",  "followers": 32_900, "engagements":  4_400, "engagement_rate": 2.1},
            {"platform": "x",         "followers": 22_100, "engagements":  4_100, "engagement_rate": 3.8},
            {"platform": "tiktok",    "followers": 10_020, "engagements":  2_310, "engagement_rate": 5.4},
        ],
        "engagements_series": _series(30, 1200, 320),
        "impressions_series": _series(30, 65000, 12000),
        "top_posts": sorted(POSTS, key=lambda p: p["metrics"]["engagements"], reverse=True)[:5],
    }


def paid_overview():
    total_spent = sum(c["spent"] for c in CAMPAIGNS)
    total_conv = sum(c["conversions"] for c in CAMPAIGNS)
    avg_roas = round(sum(c["roas"] for c in CAMPAIGNS) / max(len(CAMPAIGNS), 1), 2)
    return {
        "summary": {
            "spent_total":   {"value": round(total_spent, 2), "change_pct": 8.4},
            "conversions":   {"value": total_conv, "change_pct": 15.2},
            "average_roas":  {"value": avg_roas, "change_pct": 0.9},
            "active_campaigns": {"value": sum(1 for c in CAMPAIGNS if c["status"] == "active"), "change_pct": 0},
        },
        "spend_series": _series(30, 3200, 800),
        "conv_series":  _series(30, 70, 20),
        "by_platform": [
            {"platform": "meta",     "spent": 84_300, "conv":  920, "roas": 3.1},
            {"platform": "google",   "spent": 62_400, "conv":  705, "roas": 2.7},
            {"platform": "linkedin", "spent": 31_900, "conv":  220, "roas": 1.9},
            {"platform": "tiktok",   "spent": 12_400, "conv":  140, "roas": 2.4},
        ],
        "campaigns": CAMPAIGNS[:5],
    }


def home_dashboard():
    today = _now().date()
    scheduled_today = [p for p in POSTS if p.get("scheduled_at", "").startswith(str(today)) and p["status"] == "scheduled"]
    pending = [p for p in POSTS if p["status"] == "needs_approval"]
    new_comments = [c for c in COMMENTS if c["status"] == "new"]
    leads_30d = [l for l in SOCIAL_LEADS if datetime.fromisoformat(l["created_at"].replace("Z", "+00:00")) > _now() - timedelta(days=30)]
    spend_today = round(sum(random.uniform(120, 480) for _ in range(8)), 2)
    return {
        "kpis": {
            "scheduled_today":   len(scheduled_today),
            "pending_approvals": len(pending),
            "new_comments":      len(new_comments),
            "active_campaigns":  sum(1 for c in CAMPAIGNS if c["status"] == "active"),
            "spend_today":       spend_today,
            "leads_this_month":  len(leads_30d),
            "engagement_rate":   4.8,
            "sync_issues":       sum(1 for c in CONNECTIONS if c["status"] != "connected"),
        },
        "connections_health": CONNECTIONS,
        "publishing_queue":   sorted(scheduled_today, key=lambda p: p["scheduled_at"])[:6],
        "recent_engagement":  sorted(COMMENTS, key=lambda c: c["received_at"], reverse=True)[:6],
        "top_content":        sorted([p for p in POSTS if p["status"] == "published"], key=lambda p: p["metrics"]["engagements"], reverse=True)[:5],
        "paid_summary": {
            "spend_today": spend_today,
            "active_campaigns": sum(1 for c in CAMPAIGNS if c["status"] == "active"),
            "best_campaign": max(CAMPAIGNS, key=lambda c: c["roas"]),
        },
    }


def platform_comparison():
    return {
        "metrics": ["followers", "engagement_rate", "ctr", "conv_rate"],
        "rows": [
            {"platform": "instagram", "followers": 78_200, "engagement_rate": 6.1, "ctr": 1.4, "conv_rate": 2.2},
            {"platform": "linkedin",  "followers": 41_100, "engagement_rate": 4.3, "ctr": 0.9, "conv_rate": 3.1},
            {"platform": "facebook",  "followers": 32_900, "engagement_rate": 2.1, "ctr": 0.7, "conv_rate": 1.4},
            {"platform": "x",         "followers": 22_100, "engagement_rate": 3.8, "ctr": 1.1, "conv_rate": 0.9},
            {"platform": "tiktok",    "followers": 10_020, "engagement_rate": 5.4, "ctr": 1.8, "conv_rate": 1.7},
        ],
    }


def sentiment_distribution():
    pos = sum(1 for c in COMMENTS if c["sentiment"] == "positive")
    neg = sum(1 for c in COMMENTS if c["sentiment"] == "negative")
    neu = len(COMMENTS) - pos - neg
    return {"positive": pos, "neutral": neu, "negative": neg, "series": _series(14, 12, 4)}


def lead_attribution():
    grouped: Dict[str, int] = {}
    for lead in SOCIAL_LEADS:
        grouped[lead["source_channel"]] = grouped.get(lead["source_channel"], 0) + 1
    return {
        "by_channel": [{"channel": k, "leads": v} for k, v in grouped.items()],
        "trend": _series(30, 8, 4),
    }


def engagement_breakdown():
    return {
        "by_type": [
            {"type": "likes",     "value": 24_300},
            {"type": "comments",  "value":  3_900},
            {"type": "shares",    "value":  1_240},
            {"type": "saves",     "value":  2_010},
            {"type": "video_views","value": 134_500},
        ],
        "series": _series(30, 1500, 400),
    }


def content_performance():
    return sorted(POSTS, key=lambda p: p["metrics"]["engagements"], reverse=True)[:20]


# ---------------------------------------------------------------------------
# REPORTS + DASHBOARDS scaffolding
# ---------------------------------------------------------------------------
REPORTS = [
    {"id": "rep_001", "name": "Monthly executive — social",       "owner": "Aarav Rao",    "schedule": "Monthly",  "last_run": (_now() - timedelta(days=4)).isoformat()},
    {"id": "rep_002", "name": "Weekly engagement digest",          "owner": "Neha Kapoor",  "schedule": "Weekly",   "last_run": (_now() - timedelta(days=1)).isoformat()},
    {"id": "rep_003", "name": "Paid campaign — Black Friday",      "owner": "Vikram Singh", "schedule": "Manual",   "last_run": (_now() - timedelta(days=2)).isoformat()},
    {"id": "rep_004", "name": "Lead attribution by source",        "owner": "Priya Iyer",   "schedule": "Weekly",   "last_run": (_now() - timedelta(hours=18)).isoformat()},
]

DASHBOARDS = [
    {"id": "dash_001", "name": "Executive social pulse",       "owner": "Aarav Rao",   "tiles": 12, "shared_with": 18},
    {"id": "dash_002", "name": "Engagement deep-dive",          "owner": "Neha Kapoor", "tiles":  9, "shared_with":  6},
    {"id": "dash_003", "name": "Paid acquisition scorecard",    "owner": "Vikram Singh","tiles": 14, "shared_with": 11},
]

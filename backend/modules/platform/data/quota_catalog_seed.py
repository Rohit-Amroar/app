"""
Quota Catalog Seed (Round 2 / Batch C — Apr 30 2026)
====================================================

Canonical list of quota keys the platform recognises.

Each row:
    {
        "key":           str   — globally unique, dot-namespaced.
        "label":         str   — human readable.
        "description":   str
        "default_limit": int   — if a tenant has no override, this applies.
        "period":        str   — monthly | daily | total
        "unit":          str   — count | bytes | seats | requests
        "scope":         str   — tenant | user
        "category":      str   — usage | api | storage | identity
        "is_active":     bool
        "sort_order":    int
    }

Tenants override `default_limit` via `tenant_quotas` rows. Usage is tracked
in the same `tenant_quotas` doc with `current_usage` + `window_start`.

This catalog is purely informational — enforcement is opt-in via the
`enforce_quota("<key>")` dependency (Batch C).
"""
from __future__ import annotations

from typing import Any, Dict, List

QUOTA_CATALOG: List[Dict[str, Any]] = [
    # ---- DocFlow usage ----
    {
        "key": "docflow.documents_sent_monthly",
        "label": "Documents Sent — Monthly",
        "description": "Number of documents (template sends + package runs) initiated per calendar month.",
        "default_limit": 500,
        "period": "monthly",
        "unit": "count",
        "scope": "tenant",
        "category": "usage",
        "is_active": True,
        "sort_order": 10,
    },
    {
        "key": "docflow.templates_total",
        "label": "Templates — Total",
        "description": "Hard cap on total active templates per tenant.",
        "default_limit": 100,
        "period": "total",
        "unit": "count",
        "scope": "tenant",
        "category": "usage",
        "is_active": True,
        "sort_order": 20,
    },
    {
        "key": "docflow.recipients_per_send",
        "label": "Recipients per Send",
        "description": "Maximum recipients per single document/package send.",
        "default_limit": 50,
        "period": "total",
        "unit": "count",
        "scope": "tenant",
        "category": "usage",
        "is_active": True,
        "sort_order": 30,
    },
    # ---- API ----
    {
        "key": "api.requests_daily",
        "label": "Public API Requests — Daily",
        "description": "Number of public API requests per UTC day.",
        "default_limit": 10000,
        "period": "daily",
        "unit": "requests",
        "scope": "tenant",
        "category": "api",
        "is_active": True,
        "sort_order": 100,
    },
    {
        "key": "webhook.deliveries_daily",
        "label": "Webhook Deliveries — Daily",
        "description": "Outbound webhook calls per UTC day.",
        "default_limit": 5000,
        "period": "daily",
        "unit": "requests",
        "scope": "tenant",
        "category": "api",
        "is_active": True,
        "sort_order": 110,
    },
    # ---- Storage ----
    {
        "key": "storage.bytes_total",
        "label": "Total Storage",
        "description": "Total bytes used across uploaded PDFs, signed copies, and attachments.",
        "default_limit": 10 * 1024 * 1024 * 1024,  # 10 GB
        "period": "total",
        "unit": "bytes",
        "scope": "tenant",
        "category": "storage",
        "is_active": True,
        "sort_order": 200,
    },
    # ---- Identity ----
    {
        "key": "users.active_seats",
        "label": "Active User Seats",
        "description": "Active (non-frozen) users in this tenant.",
        "default_limit": 25,
        "period": "total",
        "unit": "seats",
        "scope": "tenant",
        "category": "identity",
        "is_active": True,
        "sort_order": 300,
    },
]


__all__ = ["QUOTA_CATALOG"]

#!/usr/bin/env python3
"""
Round 1 / Workstream C — App Registry seed for `lightning_builder` and `clu_bot`.

Idempotent and additive. Inserts two missing rows into the `app_registry`
collection so they fall under the unified Phase 5 authorization umbrella
(PLATFORM_APP_GATES_ENABLED + require_app_access_dep).

Usage
-----
    cd /app/backend
    python scripts/seed_round1_apps.py             # apply
    python scripts/seed_round1_apps.py --dry-run   # preview only
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime, timezone

# Make backend imports work when invoked directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.database import db  # noqa: E402

ROUND1_APPS = [
    {
        "app_code": "lightning_builder",
        "api_name": "lightning_builder",
        "label": "Lightning Page Builder",
        "description": "Drag-and-drop page layout builder for record detail pages.",
        "category": "setup_utility",
        "app_type": "system",
        "default_icon": "Layers",
        "default_route": "/setup/lightning-builder",
        "legacy_route": "/setup/lightning-builder",
        "legacy_module_codes": ["lightning_builder"],
        # Same plan tier as Schema Builder — admin console only.
        "license_code": "ADMIN_CONSOLE_SEAT",
        "show_in_launcher": False,
        "show_in_app_manager": False,
        "show_in_setup": True,
        "is_default_app_eligible": False,
        "is_label_renamable": False,
        "is_icon_replaceable": False,
        "supports_page_builder": False,
        "supports_custom_app_pages": False,
        "sort_order": 290,
        "dependency_rules": [],
        "is_active": True,
    },
    {
        "app_code": "clu_bot",
        "api_name": "clu_bot",
        "label": "CLU-BOT",
        "description": "AI-powered CRM Assistant with chat, analytics, and reports.",
        "category": "business_app",
        "app_type": "packaged",
        "default_icon": "Bot",
        "default_route": "/clu-bot",
        "legacy_route": "/clu-bot",
        "legacy_module_codes": ["clu_bot"],
        # No dedicated license code yet — gate by entitlement only.
        "license_code": None,
        "show_in_launcher": True,
        "show_in_app_manager": True,
        "show_in_setup": False,
        "is_default_app_eligible": False,
        "is_label_renamable": False,
        "is_icon_replaceable": False,
        "supports_page_builder": False,
        "supports_custom_app_pages": False,
        "sort_order": 120,
        "dependency_rules": [],
        "is_active": True,
    },
]

SEED_VERSION = "round1.v1"


async def seed(dry_run: bool = False) -> int:
    coll = db["app_registry"]
    created = updated = unchanged = 0
    for app in ROUND1_APPS:
        existing = await coll.find_one({"app_code": app["app_code"]}, {"_id": 0})
        now = datetime.now(timezone.utc)
        doc = {**app, "seed_version": SEED_VERSION, "updated_at": now}
        if existing is None:
            doc["created_at"] = now
            print(f"[CREATE] {app['app_code']}")
            if not dry_run:
                await coll.insert_one(doc)
            created += 1
            continue

        # Compare without timestamps / seed_version to detect real diffs.
        diff_keys = [
            k for k in app
            if existing.get(k) != app[k]
        ]
        if not diff_keys:
            print(f"[UNCHANGED] {app['app_code']}")
            unchanged += 1
            continue

        print(f"[UPDATE] {app['app_code']} diff_keys={diff_keys}")
        if not dry_run:
            await coll.update_one(
                {"app_code": app["app_code"]},
                {"$set": doc},
            )
        updated += 1

    print(
        f"\nSummary: created={created} updated={updated} unchanged={unchanged} "
        f"dry_run={dry_run}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Round 1 app_registry rows.")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writes.")
    args = parser.parse_args()
    return asyncio.run(seed(dry_run=args.dry_run))


if __name__ == "__main__":
    sys.exit(main())

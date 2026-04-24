"""
Manual one-off runner for Phase 1 platform seeders.

Usage (from /app/backend):
    python -m scripts.seed_platform_phase1

Idempotent — same code path as the startup hook. Safe to run against
production any number of times.
"""
import asyncio
import logging
import os
import sys
from pathlib import Path

# Allow running from /app/backend
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

from modules.platform.services import (  # noqa: E402
    seed_app_registry,
    seed_permission_catalog,
    seed_system_permission_groups,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    mongo_url = os.environ.get("MONGO_URL")
    db_name = os.environ.get("DB_NAME")

    if not mongo_url or not db_name:
        raise RuntimeError(
            "MONGO_URL and DB_NAME must be set in the environment."
        )

    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]

    logger.info("=== Phase 1 platform seed START ===")
    r1 = await seed_app_registry(db)
    r2 = await seed_permission_catalog(db)
    r3 = await seed_system_permission_groups(db)
    logger.info("=== Phase 1 platform seed COMPLETE ===")

    print("app_registry       :", r1)
    print("permission_catalog :", r2)
    print("permission_groups  :", r3)

    client.close()


if __name__ == "__main__":
    asyncio.run(main())

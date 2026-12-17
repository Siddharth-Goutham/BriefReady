from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from config import Config
from services.demo_store import DEMO_WORKSPACE_TOKEN, DemoStore
from services.scope_cache import ScopeCacheStore
from services.share_store import ShareStore, resolve_sqlite_path

BASE_DIR = Path(__file__).resolve().parent
RAILWAY_VOLUME_DB = Path("/app/data/briefready.db")


def _table_count(conn: Any, table_name: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table_name}").fetchone()  # noqa: S608
    if row is None:
        return 0
    return int(row["cnt"] if isinstance(row, dict) or hasattr(row, "keys") else row[0])


def reset_demo_target(db_target: str) -> dict[str, Any]:
    """Wipe briefs, share links, scope cache, and billing tier for one database target."""
    share_store = ShareStore(db_path=db_target)
    scope_cache = ScopeCacheStore(db_path=db_target)
    demo_store = DemoStore(db_path=db_target, share_store=share_store)

    with demo_store._connect() as conn:
        deleted_briefs = _table_count(conn, "workspace_briefs")
    with share_store._connect() as conn:
        deleted_shares = _table_count(conn, "shared_briefs")
    with scope_cache._connect() as conn:
        deleted_extract_cache = _table_count(conn, "extraction_cache")
        deleted_forks_cache = _table_count(conn, "forks_cache")

    scope_cache.clear()
    billing = demo_store.reset_demo_state()
    brief_count = len(demo_store.list_workspace_briefs(DEMO_WORKSPACE_TOKEN))
    return {
        "target": db_target,
        "deleted_briefs": deleted_briefs,
        "deleted_shares": deleted_shares,
        "deleted_extract_cache": deleted_extract_cache,
        "deleted_forks_cache": deleted_forks_cache,
        "plan_tier": billing["plan_tier"],
        "monthly_used": billing["monthly_used"],
        "monthly_limit": billing["monthly_limit"],
        "company_name": billing.get("company_name") or "",
        "brief_count": brief_count,
    }


def resolve_reset_targets(explicit_db: str | None = None) -> list[str]:
    """Return all active SQLite/Postgres targets to reset cleanly."""
    if explicit_db:
        return [resolve_sqlite_path(explicit_db, BASE_DIR)]

    targets: list[str] = []
    raw_db_url = os.getenv("DATABASE_URL", Config.DATABASE_URL).strip()
    briefready_db_path = os.getenv("BRIEFREADY_DB_PATH", "").strip()

    primary_raw = raw_db_url or briefready_db_path
    primary = resolve_sqlite_path(primary_raw, BASE_DIR)
    targets.append(primary)

    if briefready_db_path:
        explicit_env_target = resolve_sqlite_path(briefready_db_path, BASE_DIR)
        if explicit_env_target not in targets:
            targets.append(explicit_env_target)

    if RAILWAY_VOLUME_DB.exists() and str(RAILWAY_VOLUME_DB) not in targets:
        targets.append(str(RAILWAY_VOLUME_DB))

    return targets


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reset BriefReady demo briefs, share links, cache, and plan state to Starter (0/3)."
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Optional explicit SQLite path or DATABASE_URL target.",
    )
    args = parser.parse_args()

    for target in resolve_reset_targets(args.db):
        summary = reset_demo_target(target)
        print(
            f"Reset {summary['target']}: "
            f"cleared briefs={summary['deleted_briefs']}, "
            f"shares={summary['deleted_shares']}, "
            f"cache={summary['deleted_extract_cache'] + summary['deleted_forks_cache']} | "
            f"state: briefs={summary['brief_count']}, "
            f"plan={summary['plan_tier']}, "
            f"quota={summary['monthly_used']}/{summary['monthly_limit']}, "
            f"company_name={summary['company_name']!r}"
        )


if __name__ == "__main__":
    main()

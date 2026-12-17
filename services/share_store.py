from __future__ import annotations

import json
import os
import re
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Literal

from services.db_adapter import DatabaseBackend, resolve_database_target

IST_TZ = timezone(timedelta(hours=5, minutes=30))
_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def _utc_and_ist_timestamp() -> str:
    now_ist = datetime.now(IST_TZ)
    return now_ist.strftime("%d %b %Y, %I:%M %p IST")


def _make_slug(project_title: str) -> str:
    base = _SLUG_CLEAN_RE.sub("-", (project_title or "brief").lower()).strip("-")
    prefix = "-".join(part for part in base.split("-")[:3] if part)[:24] or "brief"
    suffix = secrets.token_hex(3)
    return f"{prefix}-{suffix}"


def resolve_sqlite_path(
    database_url: str,
    base_dir: Path,
    *,
    volume_mount_path: str | None = None,
) -> str:
    """Resolve DATABASE_URL into PostgreSQL DSN, mounted volume path, or local SQLite path."""
    resolved_mount = (
        volume_mount_path
        if volume_mount_path is not None
        else os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip()
    )
    return resolve_database_target(
        database_url,
        base_dir,
        volume_mount_path=resolved_mount or None,
    )


@dataclass(frozen=True)
class SharedBriefRecord:
    """Persisted shareable client brief with optional locked client choices."""

    slug: str
    project_title: str
    summary_text: str
    confirmed: list[dict[str, Any]]
    forks: list[dict[str, Any]]
    hourly_rate: float
    domain: str
    brief_draft: str
    locked_choices: dict[str, Literal["option_a", "option_b"]] | None
    locked_total_hours: float | None
    locked_total_cost: float | None
    locked_at: str | None
    client_note: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "project_title": self.project_title,
            "summary_text": self.summary_text,
            "confirmed": self.confirmed,
            "forks": self.forks,
            "hourly_rate": self.hourly_rate,
            "domain": self.domain,
            "brief_draft": self.brief_draft,
            "locked_choices": self.locked_choices,
            "locked_total_hours": self.locked_total_hours,
            "locked_total_cost": self.locked_total_cost,
            "locked_at": self.locked_at,
            "client_note": self.client_note,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class ShareStore:
    """SQLite/PostgreSQL persistence store for shareable /share/<slug> client tap links."""

    def __init__(
        self,
        db_path: str,
        *,
        pg_connect_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.db_path = db_path
        self._db = DatabaseBackend(db_path, pg_connect_factory=pg_connect_factory)
        self._init_schema()

    @contextmanager
    def _connect(self):
        with self._db.connect() as conn:
            yield conn

    def _init_schema(self) -> None:
        float_col = self._db.float_type
        with self._connect() as conn:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS shared_briefs (
                    slug TEXT PRIMARY KEY,
                    project_title TEXT NOT NULL,
                    summary_text TEXT NOT NULL,
                    confirmed_json TEXT NOT NULL,
                    forks_json TEXT NOT NULL,
                    hourly_rate {float_col} NOT NULL,
                    domain TEXT NOT NULL,
                    brief_draft TEXT NOT NULL,
                    locked_choices_json TEXT,
                    locked_total_hours {float_col},
                    locked_total_cost {float_col},
                    locked_at TEXT,
                    client_note TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def _row_to_record(self, row: Any) -> SharedBriefRecord:
        locked_raw = row["locked_choices_json"]
        return SharedBriefRecord(
            slug=row["slug"],
            project_title=row["project_title"],
            summary_text=row["summary_text"],
            confirmed=json.loads(row["confirmed_json"]),
            forks=json.loads(row["forks_json"]),
            hourly_rate=float(row["hourly_rate"]),
            domain=row["domain"],
            brief_draft=row["brief_draft"],
            locked_choices=json.loads(locked_raw) if locked_raw else None,
            locked_total_hours=(
                float(row["locked_total_hours"])
                if row["locked_total_hours"] is not None
                else None
            ),
            locked_total_cost=(
                float(row["locked_total_cost"])
                if row["locked_total_cost"] is not None
                else None
            ),
            locked_at=row["locked_at"],
            client_note=row["client_note"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def save_share(
        self,
        *,
        project_title: str,
        summary_text: str,
        confirmed: list[dict[str, Any]],
        forks: list[dict[str, Any]],
        hourly_rate: float,
        domain: str,
        brief_draft: str,
        slug: str | None = None,
    ) -> SharedBriefRecord:
        now = _utc_and_ist_timestamp()
        resolved_slug = slug.strip() if slug and slug.strip() else _make_slug(project_title)

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM shared_briefs WHERE slug = ?",
                (resolved_slug,),
            ).fetchone()

            if existing:
                if existing["locked_at"]:
                    raise ValueError("Client choices are already locked for this brief.")
                conn.execute(
                    """
                    UPDATE shared_briefs
                    SET project_title = ?,
                        summary_text = ?,
                        confirmed_json = ?,
                        forks_json = ?,
                        hourly_rate = ?,
                        domain = ?,
                        brief_draft = ?,
                        updated_at = ?
                    WHERE slug = ?
                    """,
                    (
                        project_title,
                        summary_text,
                        json.dumps(confirmed),
                        json.dumps(forks),
                        float(hourly_rate),
                        domain,
                        brief_draft,
                        now,
                        resolved_slug,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO shared_briefs (
                        slug, project_title, summary_text, confirmed_json, forks_json,
                        hourly_rate, domain, brief_draft, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        resolved_slug,
                        project_title,
                        summary_text,
                        json.dumps(confirmed),
                        json.dumps(forks),
                        float(hourly_rate),
                        domain,
                        brief_draft,
                        now,
                        now,
                    ),
                )

            row = conn.execute(
                "SELECT * FROM shared_briefs WHERE slug = ?",
                (resolved_slug,),
            ).fetchone()
        return self._row_to_record(row)

    def get_share(self, slug: str) -> SharedBriefRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM shared_briefs WHERE slug = ?",
                (slug,),
            ).fetchone()
        return self._row_to_record(row) if row else None

    def lock_choices(
        self,
        slug: str,
        choices: dict[str, str],
        *,
        client_note: str = "",
    ) -> SharedBriefRecord | None:
        record = self.get_share(slug)
        if record is None:
            return None

        validated_choices: dict[str, Literal["option_a", "option_b"]] = {}
        total_hours = 0.0
        total_cost = 0.0

        for fork in record.forks:
            slot = fork.get("slot")
            if not slot:
                continue
            pick = choices.get(slot, "option_a")
            if pick not in ("option_a", "option_b"):
                raise ValueError(f"Invalid choice '{pick}' for slot '{slot}'.")
            validated_choices[slot] = pick
            chosen_opt = fork[pick]
            hrs = float(chosen_opt.get("hours", 0.0))
            cost = round(hrs * record.hourly_rate, 2)
            total_hours += hrs
            total_cost += cost

        total_hours = round(total_hours, 2)
        total_cost = round(total_cost, 2)
        locked_at = _utc_and_ist_timestamp()
        clean_note = client_note.strip()[:500] if client_note else ""

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE shared_briefs
                SET locked_choices_json = ?,
                    locked_total_hours = ?,
                    locked_total_cost = ?,
                    locked_at = ?,
                    client_note = ?,
                    updated_at = ?
                WHERE slug = ?
                """,
                (
                    json.dumps(validated_choices),
                    total_hours,
                    total_cost,
                    locked_at,
                    clean_note,
                    locked_at,
                    slug,
                ),
            )

        return self.get_share(slug)

    def update_share_forks(
        self,
        slug: str,
        *,
        forks: list[dict[str, Any]],
        hourly_rate: float,
        domain: str | None = None,
    ) -> SharedBriefRecord | None:
        """Update forks & hourly rate for an unlocked /share/<slug> record."""
        if not slug:
            return None
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM shared_briefs WHERE slug = ?",
                (slug,),
            ).fetchone()
            if existing is None:
                return None
            if existing["locked_at"]:
                raise ValueError("Client choices are already locked for this brief.")
            next_domain = (domain or existing["domain"] or "digital_web").strip() or "digital_web"
            conn.execute(
                """
                UPDATE shared_briefs
                SET forks_json = ?,
                    hourly_rate = ?,
                    domain = ?,
                    updated_at = ?
                WHERE slug = ?
                """,
                (
                    json.dumps(forks, ensure_ascii=False),
                    float(hourly_rate),
                    next_domain,
                    now,
                    slug,
                ),
            )
        return self.get_share(slug)


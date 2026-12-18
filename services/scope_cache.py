from __future__ import annotations

import hashlib
import json
import re
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable

from services.db_adapter import DatabaseBackend

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_message_for_hash(sanitized_text: str) -> str:
    """Normalize line endings and whitespace runs before hashing a masked message."""
    return _WHITESPACE_RE.sub(" ", (sanitized_text or "").strip())


def compute_extract_cache_key(
    sanitized_text: str,
    *,
    model_signature: str = "",
    template_id: str | None = None,
    refinement_revision: int = 0,
) -> str:
    """Compute a deterministic SHA-256 key for an extraction request."""
    normalized = normalize_message_for_hash(sanitized_text)
    tmpl = (template_id or "").strip().lower()
    rev = max(0, int(refinement_revision or 0))
    parts = ["extract:v1"]
    if tmpl:
        parts.append(f"tmpl:{tmpl}")
    if rev:
        parts.append(f"rev:{rev}")
    parts.extend([model_signature, normalized])
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_forks_cache_key(
    sanitized_text: str,
    *,
    confirmed: list[dict[str, Any]],
    unclear: list[dict[str, Any]],
    missing: list[dict[str, Any]],
    hourly_rate: float,
    model_signature: str = "",
    template_id: str | None = None,
    refinement_revision: int = 0,
) -> str:
    """Compute a deterministic SHA-256 key for a fork-generation request."""
    normalized = normalize_message_for_hash(sanitized_text)
    tmpl = (template_id or "").strip().lower()
    rev = max(0, int(refinement_revision or 0))
    items_canonical = json.dumps(
        {
            "confirmed": confirmed,
            "unclear": unclear,
            "missing": missing,
            "hourly_rate": round(float(hourly_rate), 4),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    parts = ["forks:v1"]
    if tmpl:
        parts.append(f"tmpl:{tmpl}")
    if rev:
        parts.append(f"rev:{rev}")
    parts.extend([model_signature, normalized, items_canonical])
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ScopeCacheStore:
    """Thread-safe in-memory + SQLite/PostgreSQL cache keyed by masked message hashes."""

    def __init__(
        self,
        db_path: str,
        *,
        pg_connect_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._extract_mem: dict[str, dict[str, Any]] = {}
        self._forks_mem: dict[str, dict[str, Any]] = {}
        self._db = DatabaseBackend(db_path, pg_connect_factory=pg_connect_factory)
        self._init_schema()

    @contextmanager
    def _connect(self):
        with self._db.connect() as conn:
            yield conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS extraction_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS forks_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _clone(data: dict[str, Any]) -> dict[str, Any]:
        return json.loads(json.dumps(data))

    def _get(self, table: str, mem: dict[str, dict[str, Any]], key: str) -> dict[str, Any] | None:
        with self._lock:
            cached = mem.get(key)
            if cached is not None:
                return self._clone(cached)

            with self._connect() as conn:
                row = conn.execute(
                    f"SELECT payload_json FROM {table} WHERE cache_key = ?",  # noqa: S608
                    (key,),
                ).fetchone()
            if row is None:
                return None
            loaded = json.loads(row["payload_json"])
            mem[key] = loaded
            return self._clone(loaded)

    def _set(self, table: str, mem: dict[str, dict[str, Any]], key: str, value: dict[str, Any]) -> None:
        snapshot = self._clone(value)
        serialized = json.dumps(snapshot, ensure_ascii=False)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            mem[key] = snapshot
            with self._connect() as conn:
                conn.execute(
                    f"""
                    INSERT INTO {table} (cache_key, payload_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        payload_json = excluded.payload_json,
                        updated_at = excluded.updated_at
                    """,  # noqa: S608
                    (key, serialized, now),
                )

    def get_extraction(self, cache_key: str) -> dict[str, Any] | None:
        return self._get("extraction_cache", self._extract_mem, cache_key)

    def set_extraction(self, cache_key: str, payload: dict[str, Any]) -> None:
        self._set("extraction_cache", self._extract_mem, cache_key, payload)

    def get_forks(self, cache_key: str) -> dict[str, Any] | None:
        return self._get("forks_cache", self._forks_mem, cache_key)

    def set_forks(self, cache_key: str, payload: dict[str, Any]) -> None:
        self._set("forks_cache", self._forks_mem, cache_key, payload)

    def delete_extraction(self, cache_key: str) -> None:
        """Evict a specific extraction cache key from memory and storage."""
        if not cache_key:
            return
        with self._lock:
            self._extract_mem.pop(cache_key, None)
            with self._connect() as conn:
                conn.execute(
                    "DELETE FROM extraction_cache WHERE cache_key = ?",
                    (cache_key,),
                )

    def delete_forks(self, cache_key: str) -> None:
        """Evict a specific forks cache key from memory and storage."""
        if not cache_key:
            return
        with self._lock:
            self._forks_mem.pop(cache_key, None)
            with self._connect() as conn:
                conn.execute(
                    "DELETE FROM forks_cache WHERE cache_key = ?",
                    (cache_key,),
                )

    def clear(self) -> None:
        """Clear cached extractions and forks from memory and database tables."""
        with self._lock:
            self._extract_mem.clear()
            self._forks_mem.clear()
            with self._connect() as conn:
                conn.execute("DELETE FROM extraction_cache")
                conn.execute("DELETE FROM forks_cache")

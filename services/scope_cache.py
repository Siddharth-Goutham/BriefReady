from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_message_for_hash(sanitized_text: str) -> str:
    """Normalize line endings and whitespace runs before hashing a masked message."""
    return _WHITESPACE_RE.sub(" ", (sanitized_text or "").strip())


def compute_extract_cache_key(sanitized_text: str, *, model_signature: str = "") -> str:
    """Compute a deterministic SHA-256 key for an extraction request."""
    normalized = normalize_message_for_hash(sanitized_text)
    payload = f"extract:v1|{model_signature}|{normalized}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_forks_cache_key(
    sanitized_text: str,
    *,
    confirmed: list[dict[str, Any]],
    unclear: list[dict[str, Any]],
    missing: list[dict[str, Any]],
    hourly_rate: float,
    model_signature: str = "",
) -> str:
    """Compute a deterministic SHA-256 key for a fork-generation request."""
    normalized = normalize_message_for_hash(sanitized_text)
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
    payload = f"forks:v1|{model_signature}|{normalized}|{items_canonical}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ScopeCacheStore:
    """Thread-safe in-memory + SQLite cache keyed by normalized masked message hashes."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._extract_mem: dict[str, dict[str, Any]] = {}
        self._forks_mem: dict[str, dict[str, Any]] = {}
        self._memory_conn = (
            sqlite3.connect(db_path, check_same_thread=False)
            if db_path == ":memory:"
            else None
        )
        if self._memory_conn is not None:
            self._memory_conn.row_factory = sqlite3.Row
        self._init_schema()

    @contextmanager
    def _connect(self):
        if self._memory_conn is not None:
            with self._memory_conn:
                yield self._memory_conn
            return

        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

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

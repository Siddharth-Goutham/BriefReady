from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable


def is_postgres_dsn(target: str) -> bool:
    """Return True if target is a PostgreSQL connection string."""
    lower = (target or "").strip().lower()
    return lower.startswith(("postgres://", "postgresql://", "postgresql+psycopg2://"))


def normalize_postgres_dsn(target: str) -> str:
    """Normalize Railway/Heroku Postgres URL schemes for psycopg2."""
    raw = (target or "").strip()
    if raw.startswith("postgresql+psycopg2://"):
        return "postgresql://" + raw[len("postgresql+psycopg2://") :]
    if raw.startswith("postgres://"):
        return "postgresql://" + raw[len("postgres://") :]
    return raw


def resolve_database_target(
    database_url: str,
    base_dir: Path,
    *,
    volume_mount_path: str | None = None,
) -> str:
    """Resolve DATABASE_URL into PostgreSQL DSN, mounted volume SQLite, or local SQLite."""
    raw = (database_url or "").strip()

    if is_postgres_dsn(raw):
        return normalize_postgres_dsn(raw)

    if not raw:
        mount = (volume_mount_path or "").strip()
        if mount:
            vol_path = Path(mount) / "briefready.db"
            vol_path.parent.mkdir(parents=True, exist_ok=True)
            return str(vol_path)
        return str(base_dir / "briefready.db")

    if raw in (":memory:", "sqlite:///:memory:"):
        return ":memory:"

    if raw.startswith("sqlite:///"):
        file_part = raw[len("sqlite:///") :]
        path = Path(file_part)
        if not path.is_absolute() and not file_part.startswith("/"):
            path = base_dir / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return str(path)

    if "://" not in raw:
        path = Path(raw)
        if not path.suffix:
            path = path / "briefready.db"
        if not path.is_absolute() and not raw.startswith("/"):
            path = base_dir / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return str(path)

    return str(base_dir / "briefready.db")


class _PostgresConnectionAdapter:
    """Adapts psycopg2 connections to sqlite3's `.execute(sql, params)` interface."""

    def __init__(self, raw_conn: Any) -> None:
        self._conn = raw_conn

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()):
        pg_sql = sql.replace("?", "%s")
        cursor = self._conn.cursor()
        cursor.execute(pg_sql, tuple(params))
        return cursor

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


class DatabaseBackend:
    """Unified SQLite / PostgreSQL persistence helper for BriefReady stores."""

    def __init__(
        self,
        db_target: str,
        *,
        pg_connect_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.db_target = db_target
        self.is_postgres = is_postgres_dsn(db_target)
        self.pg_dsn = normalize_postgres_dsn(db_target) if self.is_postgres else ""
        self.float_type = "DOUBLE PRECISION" if self.is_postgres else "REAL"
        self._pg_connect_factory = pg_connect_factory
        self._mem_lock = threading.Lock()
        self._memory_conn = (
            sqlite3.connect(":memory:", check_same_thread=False)
            if (not self.is_postgres and db_target == ":memory:")
            else None
        )
        if self._memory_conn is not None:
            self._memory_conn.row_factory = sqlite3.Row

    def _open_postgres(self) -> Any:
        if self._pg_connect_factory is not None:
            return self._pg_connect_factory(self.pg_dsn)
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL DATABASE_URL configured, but psycopg2-binary is not installed."
            ) from exc
        return psycopg2.connect(self.pg_dsn, cursor_factory=RealDictCursor)

    @contextmanager
    def connect(self):
        if self.is_postgres:
            adapter = _PostgresConnectionAdapter(self._open_postgres())
            try:
                yield adapter
                adapter.commit()
            except Exception:
                adapter.rollback()
                raise
            finally:
                adapter.close()
            return

        if self._memory_conn is not None:
            with self._mem_lock, self._memory_conn:
                yield self._memory_conn
            return

        Path(self.db_target).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_target, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

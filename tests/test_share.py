from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, ProviderEndpoint


def _sample_forks() -> list[dict]:
    return [
        {
            "rank": 1,
            "slot": "admin_editing",
            "slot_label": "Dietary & Add-On Options",
            "decision_question": "Do you want 12 cupcakes or the eggless 500g cake?",
            "matched_source": "unclear",
            "matched_topic": "Cupcakes & Eggless",
            "option_a": {
                "option": "static_code",
                "label": "Standard recipe (no add-ons)",
                "hours": 0.5,
                "cost": 500.0,
                "builders": ["lean"],
            },
            "option_b": {
                "option": "custom_dashboard",
                "label": "Cupcakes + eggless/gluten-free add-ons",
                "hours": 4.5,
                "cost": 4500.0,
                "builders": ["thorough"],
            },
            "hours_swing": 4.0,
            "cost_swing": 4000.0,
            "included": True,
        },
        {
            "rank": 2,
            "slot": "ordering_payment",
            "slot_label": "Order & Payment Flow",
            "decision_question": "How would you like to confirm payment?",
            "matched_source": "missing",
            "matched_topic": "Payment",
            "option_a": {
                "option": "enquiry_form",
                "label": "WhatsApp + 50% UPI advance",
                "hours": 1.0,
                "cost": 1000.0,
                "builders": ["lean", "typical"],
            },
            "option_b": {
                "option": "full_checkout",
                "label": "Full online checkout & UPI/card",
                "hours": 4.0,
                "cost": 4000.0,
                "builders": ["thorough"],
            },
            "hours_swing": 3.0,
            "cost_swing": 3000.0,
            "included": True,
        },
        {
            "rank": 3,
            "slot": "booking_scheduling",
            "slot_label": "Pickup & Delivery (IST)",
            "decision_question": "Excluded by freelancer",
            "matched_source": "missing",
            "matched_topic": "Delivery",
            "option_a": {
                "option": "none",
                "label": "Bakery counter pickup only",
                "hours": 0.0,
                "cost": 0.0,
                "builders": ["lean"],
            },
            "option_b": {
                "option": "live_calendar",
                "label": "Chilled van delivery & venue setup",
                "hours": 3.0,
                "cost": 3000.0,
                "builders": ["thorough"],
            },
            "hours_swing": 3.0,
            "cost_swing": 3000.0,
            "included": False,
        },
    ]


class TestShareLinksAndClientTapFlow(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "test_share.db"
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "", "", ""),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: None,
        )
        self.app = create_app(
            {"TESTING": True, "DATABASE_URL": f"sqlite:///{db_path}"},
            llm_provider=provider,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_freelancer_ui_includes_share_button_and_previews_script(self):
        self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("share-client-link-btn", html)
        self.assertIn("Share Client Link", html)
        self.assertNotIn("client-lock-banner", html)
        self.assertNotIn("forks-totals", html)
        self.assertIn("fork_previews.js", html)

    def test_create_share_link_tap_lock_and_sync_status(self):
        bad = self.client.post("/api/share", json={"project_title": "Empty"})
        self.assertEqual(bad.status_code, 400)

        create_resp = self.client.post(
            "/api/share",
            json={
                "project_title": "Aarav 30th Birthday Cake",
                "summary_text": "2 kg two-tier vanilla sponge with mango filling.",
                "domain": "product_order",
                "hourly_rate": 1000,
                "confirmed": [
                    {
                        "topic": "Cake Base",
                        "summary": "2 kg two-tier vanilla sponge",
                        "quote": "2 kg two-tier vanilla sponge",
                        "quote_verified": True,
                    }
                ],
                "forks": _sample_forks(),
                "brief_draft": "CONFIRMED SCOPE\n• Cake Base: 2 kg two-tier vanilla sponge",
            },
        )
        self.assertEqual(create_resp.status_code, 200)
        created = create_resp.get_json()
        slug = created["slug"]
        self.assertTrue(slug.startswith("aarav-30th-birthday-"))
        self.assertEqual(created["share_path"], f"/share/{slug}")
        # Excluded fork (included=False) is filtered out from the client decision page
        self.assertEqual(len(created["forks"]), 2)

        # Open /share/<slug> without login
        page_resp = self.client.get(f"/share/{slug}")
        self.assertEqual(page_resp.status_code, 200)
        page_html = page_resp.get_data(as_text=True)
        self.assertIn("Aarav 30th Birthday Cake", page_html)
        self.assertIn("Confirm &amp; Lock Choices", page_html)
        self.assertIn("fork_previews.js", page_html)
        self.assertIn("share.js", page_html)

        # Unknown slug returns 404 cleanly
        missing_resp = self.client.get("/share/does-not-exist-123")
        self.assertEqual(missing_resp.status_code, 404)

        # Invalid option value rejected
        bad_lock = self.client.post(
            f"/api/share/{slug}/lock",
            json={"choices": {"admin_editing": "option_c"}},
        )
        self.assertEqual(bad_lock.status_code, 400)

        # Client picks Option B for Dietary & Add-Ons (4.5h) and Option A for Payment (1.0h) -> 5.5h / ₹5,500
        lock_resp = self.client.post(
            f"/api/share/{slug}/lock",
            json={
                "choices": {
                    "admin_editing": "option_b",
                    "ordering_payment": "option_a",
                },
                "client_note": "Please deliver by 5:30 PM IST",
            },
        )
        self.assertEqual(lock_resp.status_code, 200)
        locked = lock_resp.get_json()
        self.assertIsNotNone(locked["locked_at"])
        self.assertEqual(locked["locked_choices"], {"admin_editing": "option_b", "ordering_payment": "option_a"})
        self.assertEqual(locked["locked_total_hours"], 5.5)
        self.assertEqual(locked["locked_total_cost"], 5500.0)
        self.assertEqual(locked["client_note"], "Please deliver by 5:30 PM IST")

        # Sync endpoint returns locked choices for freelancer workspace refresh
        sync_resp = self.client.get(f"/api/share/{slug}")
        self.assertEqual(sync_resp.status_code, 200)
        synced = sync_resp.get_json()
        self.assertEqual(synced["locked_choices"]["admin_editing"], "option_b")
        self.assertEqual(synced["locked_total_cost"], 5500.0)

        # Re-opening /share/<slug> shows Locked state
        locked_html = self.client.get(f"/share/{slug}").get_data(as_text=True)
        self.assertIn("Choices Locked", locked_html)
        self.assertIn("Confirmed &amp; Locked", locked_html)

        # Re-sharing/updating an already-locked slug is blocked cleanly (409 Conflict)
        reshare_resp = self.client.post(
            "/api/share",
            json={
                "slug": slug,
                "project_title": "Attempted Overwrite",
                "forks": _sample_forks(),
            },
        )
        self.assertEqual(reshare_resp.status_code, 409)
        reshare_data = reshare_resp.get_json()
        self.assertIn("already locked", reshare_data["error"].lower())
        self.assertEqual(reshare_data["share"]["locked_total_cost"], 5500.0)

    def test_database_resolver_and_postgres_adapter_persistence(self):
        import sqlite3
        from services.scope_cache import ScopeCacheStore
        from services.share_store import ShareStore, resolve_sqlite_path

        base = Path(self.tmpdir.name)
        self.assertEqual(
            resolve_sqlite_path("", base, volume_mount_path=""),
            str(base / "briefready.db"),
        )
        mount_dir = base / "railway_vol"
        self.assertEqual(
            resolve_sqlite_path("", base, volume_mount_path=str(mount_dir)),
            str(mount_dir / "briefready.db"),
        )
        self.assertTrue(mount_dir.exists())
        self.assertEqual(
            resolve_sqlite_path("postgres://user:pw@db.internal:5432/app", base),
            "postgresql://user:pw@db.internal:5432/app",
        )

        # Simulate a psycopg2 RealDictCursor connection backed by SQLite so Postgres path
        # (%s placeholders, DOUBLE PRECISION columns, commit/rollback) is exercised end-to-end.
        backing = sqlite3.connect(":memory:")
        backing.row_factory = sqlite3.Row
        observed_sql: list[str] = []
        observed_dsns: list[str] = []

        class _FakePgCursor:
            def __init__(self, conn):
                self._conn = conn
                self._rows = []

            def execute(self, sql, params=()):
                observed_sql.append(sql)
                sqlite_sql = sql.replace("%s", "?").replace("DOUBLE PRECISION", "REAL")
                cur = self._conn.execute(sqlite_sql, tuple(params))
                self._rows = [dict(r) for r in cur.fetchall()]

            def fetchone(self):
                return self._rows[0] if self._rows else None

        class _FakePgConn:
            def cursor(self):
                return _FakePgCursor(backing)

            def commit(self):
                backing.commit()

            def rollback(self):
                backing.rollback()

            def close(self):
                pass

        def _fake_pg_factory(dsn: str):
            observed_dsns.append(dsn)
            return _FakePgConn()

        pg_store = ShareStore(
            "postgres://u:p@pg.railway.internal:5432/briefready",
            pg_connect_factory=_fake_pg_factory,
        )
        pg_cache = ScopeCacheStore(
            "postgres://u:p@pg.railway.internal:5432/briefready",
            pg_connect_factory=_fake_pg_factory,
        )

        rec = pg_store.save_share(
            project_title="Postgres Cake Shop",
            summary_text="2 kg cake",
            confirmed=[],
            forks=_sample_forks()[:1],
            hourly_rate=1000.0,
            domain="product_order",
            brief_draft="CONFIRMED SCOPE",
        )
        loaded = pg_store.get_share(rec.slug)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.project_title, "Postgres Cake Shop")
        locked = pg_store.lock_choices(rec.slug, {"admin_editing": "option_b"})
        self.assertEqual(locked.locked_total_cost, 4500.0)

        pg_cache.set_extraction("k1", {"project_title": "Postgres Cached"})
        self.assertEqual(pg_cache.get_extraction("k1")["project_title"], "Postgres Cached")

        self.assertTrue(
            all(dsn.startswith("postgresql://") for dsn in observed_dsns)
        )
        self.assertTrue(any("DOUBLE PRECISION" in s for s in observed_sql))
        self.assertTrue(any("%s" in s for s in observed_sql))
        backing.close()


if __name__ == "__main__":
    unittest.main()

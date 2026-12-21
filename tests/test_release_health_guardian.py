import datetime as dt
import hashlib
import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import release_health_guardian as guardian
from phase9_daily import canonical


class ReleaseHealthGuardianTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            "CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT,manifest_sha256 TEXT);"
            "CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);"
        )
        self.dispatches = []
        self.auto_cfg = {
            "worker_url": "https://worker.example",
            "pages_base": "https://pages.example/site/",
        }
        self.pub_cfg = {
            "login_mode": "UNIFIED_LOGIN",
            "graph_host": "https://graph.facebook.com",
            "graph_version": "v27.0",
        }

    def tearDown(self):
        self.db.close()

    def q(self, sql, params=None):
        cur = self.db.execute(sql, params or [])
        out = [dict(x) for x in cur.fetchall()]
        self.db.commit()
        return out

    def fake_gh(self, runs=None):
        runs = runs or []

        def call(method, path, body=None):
            if method == "GET" and path.startswith("/actions/runs"):
                return 200, {"workflow_runs": runs}
            self.dispatches.append((method, path, body))
            return 204, {}

        return call

    def healthy_fetcher(self, tomorrow="2026-12-17", post_id="SUPERVISED-2026-12-17-IMAN-03"):
        slides_bytes = {i: f"slide-bytes-{i}".encode() for i in range(1, 7)}
        manifest = {
            "post_id": post_id,
            "post_date": tomorrow,
            "status": "READY",
            "slides": [
                {
                    "position": i,
                    "url": f"https://pages.example/site/media/{tomorrow}/slide-{i}.jpg",
                    "sha256": hashlib.sha256(slides_bytes[i]).hexdigest(),
                }
                for i in range(1, 7)
            ],
        }

        def fetch(url, **_kwargs):
            if url == "https://worker.example/health":
                return 200, json.dumps({"service": "deenflow-phase3", "mode": "DRY_RUN"}).encode(), None
            if url == "https://graph.facebook.com/v27.0/me?fields=id":
                return 200, json.dumps({"id": "17841400000000001"}).encode(), None
            if url == f"https://pages.example/site/manifest/{tomorrow}.json":
                return 200, json.dumps(manifest).encode(), None
            for i in range(1, 7):
                if url == f"https://pages.example/site/media/{tomorrow}/slide-{i}.jpg":
                    return 200, slides_bytes[i], None
            return 404, None, "HTTP_404"

        return fetch

    def test_missed_is_visible_and_does_not_claim_healthy(self):
        self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-17-IMAN-03','2026-12-17','iman-03','READY',NULL,NULL,'h2')")
        def run(cfg):
            return guardian.evaluate_system_health(self.q,self.fake_gh(),
                now=dt.datetime(2026,12,16,9,0,tzinfo=dt.timezone.utc),
                automation_cfg=cfg,publisher_cfg=self.pub_cfg,fetcher=self.healthy_fetcher(),
                pair_counter=lambda _:25,sleep_fn=lambda _:None)
        rep=run(self.auto_cfg)
        self.assertEqual(rep["status"],"DEGRADED_WARN")
        self.assertIn("TODAY_PUBLICATION_MISSED",[w["code"] for w in rep["warnings"]])
        self.assertEqual(run(dict(self.auto_cfg,pages_base=""))["status"],"HUMAN_ACTION_REQUIRED")

    def test_missing_today_with_next_release_ready_is_not_healthy(self):
        self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-17-IMAN-03','2026-12-17','iman-03','READY',NULL,NULL,'h2')")
        self.q("INSERT INTO execution_logs(stage,outcome,detail) VALUES('PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",
               [canonical({"date":"2026-12-16","topic_id":"draft"})])
        def audit():
            return guardian.evaluate_system_health(
                self.q,self.fake_gh(),now=dt.datetime(2026,12,16,2,5,tzinfo=dt.timezone.utc),
                automation_cfg=self.auto_cfg,publisher_cfg=self.pub_cfg,fetcher=self.healthy_fetcher(),
                pair_counter=lambda _q:25,sleep_fn=lambda _:None)
        rep=audit()
        self.assertEqual(rep["status"],"DEGRADED_WARN")
        self.assertIn("TODAY_NOT_READY",[w["code"] for w in rep["warnings"]])
        self.assertFalse(self.dispatches)
        self.q("DELETE FROM posts")
        self.assertEqual(audit()["actions"][0]["workflow"],"phase15-review.yml")

    def test_all_green_healthy_with_live_worker_pages_and_meta(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-16','huqooq-03','PUBLISHED','m1','2026-12-16T02:30:00Z','h1')")
        self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-17-IMAN-03','2026-12-17','iman-03','READY',NULL,NULL,'h2')")
        now = dt.datetime(2026, 12, 16, 11, 0, tzinfo=dt.timezone.utc)  # 16:30 IST
        rep = guardian.evaluate_system_health(
            self.q,
            self.fake_gh(),
            now=now,
            automation_cfg=self.auto_cfg,
            publisher_cfg=self.pub_cfg,
            meta_token="valid-token",
            fetcher=self.healthy_fetcher(),
            pair_counter=lambda _q: 25,
            sleep_fn=lambda _: None,
        )
        self.assertEqual(rep["status"], "HEALTHY")
        self.assertEqual(rep["blockers"], [])
        self.assertEqual(rep["warnings"], [])
        self.assertTrue(rep["worker_health"]["ok"])
        self.assertTrue(rep["meta_health"]["ok"])
        self.assertEqual(rep["pages_checks"][0]["slides_verified"], 6)
        self.assertEqual(self.dispatches, [])

    def test_stalled_tomorrow_wakes_autonomous_recovery_agent(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-16','huqooq-03','PUBLISHED','m1','2026-12-16T02:30:00Z','h1')")
        now = dt.datetime(2026, 12, 16, 11, 35, tzinfo=dt.timezone.utc)  # 17:05 IST
        rep = guardian.evaluate_system_health(
            self.q,
            self.fake_gh(),
            now=now,
            automation_cfg=self.auto_cfg,
            publisher_cfg=self.pub_cfg,
            fetcher=self.healthy_fetcher(),
            pair_counter=lambda _q: 25,
            sleep_fn=lambda _: None,
        )
        self.assertEqual(rep["status"], "RECOVERY_DISPATCHED")
        self.assertEqual(rep["blockers"], [])
        self.assertEqual(rep["actions"][0]["action"], "DISPATCHED")
        self.assertTrue(self.dispatches[0][1].endswith("/workflows/autonomous-recovery.yml/dispatches"))

    def test_expired_meta_token_flags_human_action_required(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-16','huqooq-03','PUBLISHED','m1','2026-12-16T02:30:00Z','h1')")
        self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-17-IMAN-03','2026-12-17','iman-03','READY',NULL,NULL,'h2')")
        now = dt.datetime(2026, 12, 16, 11, 0, tzinfo=dt.timezone.utc)
        base_fetch = self.healthy_fetcher()

        def bad_meta(url, **kw):
            if "graph.facebook.com" in url:
                return 401, None, "HTTP_401"
            return base_fetch(url, **kw)

        rep = guardian.evaluate_system_health(
            self.q,
            self.fake_gh(),
            now=now,
            automation_cfg=self.auto_cfg,
            publisher_cfg=self.pub_cfg,
            meta_token="expired",
            fetcher=bad_meta,
            pair_counter=lambda _q: 25,
            sleep_fn=lambda _: None,
        )
        self.assertEqual(rep["status"], "HUMAN_ACTION_REQUIRED")
        self.assertEqual(rep["blockers"][0]["code"], "META_TOKEN_INVALID")

    def test_pages_slide_mismatch_blocks_morning_ready_post(self):
        self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-17-IMAN-03','2026-12-17','iman-03','READY',NULL,NULL,'h2')")
        now = dt.datetime(2026, 12, 17, 2, 5, tzinfo=dt.timezone.utc)  # 07:35 IST
        base_fetch = self.healthy_fetcher(tomorrow="2026-12-17")

        def corrupt_slide(url, **kw):
            if url.endswith("slide-3.jpg"):
                return 200, b"corrupted", None
            return base_fetch(url, **kw)

        rep = guardian.evaluate_system_health(
            self.q,
            self.fake_gh(),
            now=now,
            automation_cfg=self.auto_cfg,
            publisher_cfg=self.pub_cfg,
            fetcher=corrupt_slide,
            pair_counter=lambda _q: 25,
            sleep_fn=lambda _: None,
        )
        self.assertEqual(rep["status"], "HUMAN_ACTION_REQUIRED")
        self.assertEqual(rep["blockers"][0]["code"], "PAGES_ASSET_UNREADY")

    def test_worker_retry_recovers_on_second_attempt(self):
        calls = {"n": 0}

        def flaky(url, **_kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                return 0, None, "NETWORK_FAILURE"
            return 200, json.dumps({"service": "deenflow-phase3"}).encode(), None

        res = guardian.probe_worker_health("https://worker.example", fetcher=flaky, sleep_fn=lambda _: None)
        self.assertTrue(res["ok"])
        self.assertEqual(calls["n"], 2)

    def test_meta_token_falls_back_to_media_id_when_me_unsupported(self):
        def fetch(url, **_kwargs):
            if "/me?fields=id" in url:
                return 400, json.dumps({"error": {"code": 100}}).encode(), "HTTP_400"
            if "/999888?fields=id" in url:
                return 200, json.dumps({"id": "999888"}).encode(), None
            return 404, None, "HTTP_404"

        res = guardian.probe_meta_token(self.pub_cfg, "valid-token", sample_media_id="999888", fetcher=fetch)
        self.assertTrue(res["ok"])
        self.assertEqual(res["account_id"], "999888")


if __name__ == "__main__":
    unittest.main()

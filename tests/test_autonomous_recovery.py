import datetime as dt, json, sqlite3, sys, unittest
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import autonomous_recovery_agent as agent
from phase9_daily import canonical, sha


class AutonomousRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            "CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT,manifest_sha256 TEXT);"
            "CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);"
        )
        self.dispatches = []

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

    def test_no_draft_restarts_phase14_only_without_future_reservation(self):
        now=dt.datetime(2026,12,21,1,0,tzinfo=dt.timezone.utc)
        self.q("INSERT INTO posts(post_id,publish_date,state) VALUES('past','2026-12-20','PUBLISHED')")
        rep=agent.diagnose_and_recover(self.q,self.fake_gh(),now=now)
        self.assertEqual([a["workflow"] for a in rep["actions"]],["phase14-generation.yml"])
        self.q("INSERT INTO posts(post_id,publish_date,state) VALUES('next','2026-12-22','READY')")
        self.assertFalse(agent.diagnose_and_recover(self.q,self.fake_gh(),now=now)["actions"])

    def test_budget_uses_real_ticket_field_and_skips_ai_dispatch(self):
        now=dt.datetime(2026,12,21,1,0,tzinfo=dt.timezone.utc)
        self.q("INSERT INTO posts(post_id,publish_date,state) VALUES('past','2026-12-20','PUBLISHED')")
        self.q("INSERT INTO execution_logs(stage,detail) VALUES('PHASE9_AI_ADMISSION',?)",
               [canonical({"upper_neurons":7500,"utc_day":"2026-12-21"})])
        rep=agent.diagnose_and_recover(self.q,self.fake_gh(),now=now)
        self.assertEqual(rep["blockers"][0]["code"],"AI_BUDGET_EXHAUSTED")
        self.assertFalse(self.dispatches)

    def test_d1_retries_reads_but_never_writes_or_auth_failures(self):
        import phase6_seed_d1 as db
        from unittest.mock import patch
        error=db.SmokeError("Cloudflare HTTP 503; temporary")
        with patch.object(db.time,"sleep"),patch.object(db,"api",side_effect=[error,[{"success":True,"results":[1]}]]) as api:
            self.assertEqual(db.remote("db","token","SELECT 1"),[1])
            self.assertEqual(api.call_count,2)
        for sql,exc in [("INSERT INTO posts VALUES (?)",error),("SELECT 1; DELETE FROM posts",error),
                        ("SELECT 1",db.SmokeError("Cloudflare HTTP 401; denied"))]:
            with patch.object(db,"api",side_effect=exc) as api,self.assertRaises(db.SmokeError):
                db.remote("db","token",sql)
            self.assertEqual(api.call_count,1)

    def test_github_lost_ack_never_replays_post(self):
        from unittest.mock import patch
        gh=agent.github_client("fixture")
        for method,n in [("GET",3),("POST",1)]:
            with patch.object(agent.time,"sleep"),patch.object(agent.urllib.request,"urlopen",side_effect=TimeoutError) as api:
                with self.assertRaises(agent.SmokeError):gh(method,"/actions/runs")
                self.assertEqual(api.call_count,n)

    def test_midnight_draft_recovery_respects_future_reservation_and_cutoff(self):
        now = dt.datetime(2026,12,21,2,45,tzinfo=dt.timezone.utc)
        self.q("INSERT INTO execution_logs(stage,outcome,detail) VALUES('PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",
               [canonical({"date":"2026-12-21","topic_id":"demo"})])
        self.assertEqual(agent.preparation_date(self.q,now-dt.timedelta(hours=8),"next"),"2026-12-21")
        rep = agent.diagnose_and_recover(self.q,self.fake_gh(),now=now)
        self.assertEqual([a["workflow"] for a in rep["actions"]],["phase15-review.yml"])
        self.assertEqual(agent.preparation_date(self.q,now+dt.timedelta(hours=3),"next"),"next")
        self.q("INSERT INTO posts(publish_date,state) VALUES('2026-12-22','READY')")
        self.assertEqual(agent.preparation_date(self.q,now,"next"),"next")
        self.assertFalse(agent.diagnose_and_recover(self.q,self.fake_gh(),now=now)["actions"])

    def test_uncertain_publish_hard_stops_all_recovery(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-14','iman-04','PUBLISH_UNCERTAIN',NULL,NULL,'h')")
        now = dt.datetime(2026, 12, 14, 15, 0, tzinfo=dt.timezone.utc)
        rep = agent.diagnose_and_recover(self.q, self.fake_gh(), now=now)
        self.assertEqual(rep["status"], "HUMAN_ACTION_REQUIRED")
        self.assertEqual(rep["blockers"][0]["code"], "PUBLICATION_UNCERTAIN")
        self.assertEqual(self.dispatches, [])

    def test_lost_ack_is_not_logged_as_dispatch(self):
        def offline(*args):
            raise agent.SmokeError("GITHUB_API_NETWORK")
        with self.assertRaises(agent.SmokeError):
            agent.dispatch_workflow(offline,set(),self.q,"phase22-daily-release.yml","one","test",limit=1)
        self.assertEqual([r["outcome"] for r in self.q("SELECT outcome FROM execution_logs ORDER BY log_id")],
                         ["CLAIMED","ACK_UNKNOWN"])
        again=agent.dispatch_workflow(self.fake_gh(),set(),self.q,"phase22-daily-release.yml","one","test",limit=1)
        self.assertEqual(again["action"],"SKIP_RECOVERY_CAP_REACHED")
        self.assertEqual(self.dispatches,[])

    def test_no_progress_preserves_next_attempt(self):
        from unittest.mock import patch
        now=dt.datetime(2026,12,14,11,0,tzinfo=dt.timezone.utc)
        with patch.object(agent,"wait_for_workflow_completion",return_value={"active":set(),"latest":{},"failures":[]}):
            rep=agent.diagnose_and_recover(self.q,self.fake_gh(),now=now,follow=True)
        self.assertEqual(len(self.dispatches),1)
        self.assertIn("NO_VERIFIED_PROGRESS",[b["code"] for b in rep["blockers"]])
        self.assertEqual([r["outcome"] for r in self.q("SELECT outcome FROM execution_logs ORDER BY log_id")],
                         ["CLAIMED","DISPATCHED"])

    def test_missing_tomorrow_dispatches_phase14_and_respects_daily_cap(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-14','iman-04','PUBLISHED','m1','2026-12-14T02:30:00Z','h1')")
        now = dt.datetime(2026, 12, 14, 11, 0, tzinfo=dt.timezone.utc)  # 16:30 IST
        gh = self.fake_gh()
        rep1 = agent.diagnose_and_recover(self.q, gh, now=now)
        rep2 = agent.diagnose_and_recover(self.q, gh, now=now)
        rep3 = agent.diagnose_and_recover(self.q, gh, now=now)
        self.assertEqual(rep1["actions"][0]["action"], "DISPATCHED")
        self.assertEqual(rep2["actions"][0]["action"], "DISPATCHED")
        self.assertEqual(rep3["actions"][0]["action"], "SKIP_RECOVERY_CAP_REACHED")
        self.assertEqual(len(self.dispatches), 2)
        self.assertTrue(self.dispatches[0][1].endswith("/workflows/phase14-generation.yml/dispatches"))

    def test_morning_ready_post_dispatches_phase21_only_inside_window(self):
        self.q("INSERT INTO posts VALUES('P2','2026-12-15','iman-04','READY',NULL,NULL,'h2')")
        in_win = dt.datetime(2026, 12, 15, 3, 15, tzinfo=dt.timezone.utc)  # 08:45 IST
        out_win = dt.datetime(2026, 12, 15, 1, 0, tzinfo=dt.timezone.utc)  # 06:30 IST
        rep_early = agent.diagnose_and_recover(self.q, self.fake_gh(), now=out_win, trigger_event="schedule")
        self.assertEqual(self.dispatches, [])
        self.assertEqual(rep_early["status"], "HEALTHY")
        rep_win = agent.diagnose_and_recover(self.q, self.fake_gh(), now=in_win, trigger_event="schedule")
        self.assertEqual(rep_win["actions"][0]["workflow"], "phase21-pilot.yml")
        self.assertEqual(self.dispatches[0][2]["inputs"], {"publish": True, "release_date": "2026-12-15"})

    def test_pipeline_advances_screen_hold_to_backup_and_pass_to_phase22(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-14','iman-04','PUBLISHED','m1','2026-12-14T02:30:00Z','h1')")
        draft = {"date": "2026-12-15", "topic_id": "huqooq-04", "writer": {"title": "t"}}
        digest = sha(canonical(draft).encode())
        rkey = "PHASE15-2026-12-15"
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE14-2026-12-15','PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)", [canonical(draft)])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_CRITIC','PROSE_PASS',?)", [rkey, canonical({"draft_sha256": digest})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_RENDER','ENCRYPTED_REVIEW_READY',?)", [rkey, canonical({"draft_sha256": digest})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE18-DAILY-2026-12-15-x','PHASE18_DAILY_SEMANTIC','SCREEN_HOLD',?)", [canonical({"date": "2026-12-15", "draft_sha256": digest})])
        now = dt.datetime(2026, 12, 14, 14, 0, tzinfo=dt.timezone.utc)
        rep = agent.diagnose_and_recover(self.q, self.fake_gh(), now=now)
        self.assertEqual(rep["tomorrow_pipeline"]["next_action"], "DISPATCH_PHASE15_BACKUP")
        self.assertTrue(self.dispatches[-1][1].endswith("/workflows/phase15-review.yml/dispatches"))

        backup = {**draft, "topic_id": "akhlaq-01", "replaces_sha256": digest}
        bdig = sha(canonical(backup).encode())
        brkey = "PHASE15-2026-12-15-alternate"
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('BACKUP-2026-12-15','DAILY_BACKUP_DRAFT','DRAFT_REVIEW_REQUIRED',?)", [canonical(backup)])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_CRITIC','PROSE_PASS',?)", [brkey, canonical({"draft_sha256": bdig})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_RENDER','ENCRYPTED_REVIEW_READY',?)", [brkey, canonical({"draft_sha256": bdig})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE18-DAILY-2026-12-15-b','PHASE18_DAILY_SEMANTIC','SCREEN_PASS',?)", [canonical({"date": "2026-12-15", "draft_sha256": bdig})])
        rep2 = agent.diagnose_and_recover(self.q, self.fake_gh(), now=now)
        self.assertEqual(rep2["tomorrow_pipeline"]["next_action"], "DISPATCH_PHASE22")
        self.assertTrue(self.dispatches[-1][1].endswith("/workflows/phase22-daily-release.yml/dispatches"))

        # Late catch-up is release-only, once per date, inside the existing window.
        late=dt.datetime(2026,12,15,6,0,tzinfo=dt.timezone.utc)
        self.assertEqual(agent.preparation_date(self.q,late,"next"),"next")
        late_report=agent.diagnose_and_recover(self.q,self.fake_gh(),now=late)
        self.assertEqual(late_report["actions"][0]["action"],"DISPATCHED")
        self.assertEqual(late_report["actions"][0]["workflow"],"phase22-daily-release.yml")
        again=agent.diagnose_and_recover(self.q,self.fake_gh(),now=late)
        self.assertEqual(again["actions"][0]["action"],"SKIP_RECOVERY_CAP_REACHED")
        self.assertEqual(agent.preparation_date(self.q,late+dt.timedelta(minutes=15),"next",release_only=True),"next")
        self.q("DELETE FROM execution_logs WHERE outcome='SCREEN_PASS'")
        self.assertEqual(agent.preparation_date(self.q,late,"next",release_only=True),"next")

    def test_transient_failed_workflow_reruns_at_most_once(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-14','iman-04','PUBLISHED','m1','2026-12-14T02:30:00Z','h1')")
        self.q("INSERT INTO posts VALUES('P2','2026-12-15','huqooq-04','READY',NULL,NULL,'h2')")
        now = dt.datetime(2026, 12, 14, 14, 0, tzinfo=dt.timezone.utc)
        runs = [{"id": 777001, "path": ".github/workflows/phase23-source-library.yml", "name": "Phase 23", "status": "completed", "conclusion": "failure", "created_at": "2026-12-14T11:00:00Z"}]
        gh = self.fake_gh(runs)
        rep1 = agent.diagnose_and_recover(self.q, gh, now=now)
        rep2 = agent.diagnose_and_recover(self.q, gh, now=now)
        self.assertEqual(len([d for d in self.dispatches if "rerun-failed-jobs" in d[1]]), 1)
        self.assertEqual(rep1["actions"][0]["action"], "RERUN_FAILED_JOBS")
        self.assertEqual(rep2["actions"], [])

    def test_follow_mode_chains_phase18_to_phase22_to_complete(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-14','iman-04','PUBLISHED','m1','2026-12-14T02:30:00Z','h1')")
        draft = {"date": "2026-12-15", "topic_id": "huqooq-02", "writer": {"title": "t"}}
        digest = sha(canonical(draft).encode())
        rkey = "PHASE15-2026-12-15"
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE14-2026-12-15','PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)", [canonical(draft)])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_CRITIC','PROSE_PASS',?)", [rkey, canonical({"draft_sha256": digest})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_RENDER','ENCRYPTED_REVIEW_READY',?)", [rkey, canonical({"draft_sha256": digest})])
        now = dt.datetime(2026, 12, 14, 15, 0, tzinfo=dt.timezone.utc)
        runs = [{"id": 100, "path": ".github/workflows/phase18-daily-screen.yml", "status": "completed", "conclusion": "success", "created_at": "2026-12-14T09:00:00Z"}]
        seq = {"n": 0}

        def chained_gh(method, path, body=None):
            if method == "GET" and path.startswith("/actions/runs"):
                return 200, {"workflow_runs": runs}
            self.dispatches.append((method, path, body))
            seq["n"] += 1
            if path.endswith("phase18-daily-screen.yml/dispatches"):
                runs.insert(0, {"id": 101, "path": ".github/workflows/phase18-daily-screen.yml", "status": "completed", "conclusion": "success", "created_at": "2026-12-14T15:00:10Z"})
                self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE18-DAILY-2026-12-15-s','PHASE18_DAILY_SEMANTIC','SCREEN_PASS',?)", [canonical({"date": "2026-12-15", "draft_sha256": digest})])
            elif path.endswith("phase22-daily-release.yml/dispatches"):
                runs.insert(0, {"id": 102, "path": ".github/workflows/phase22-daily-release.yml", "status": "completed", "conclusion": "success", "created_at": "2026-12-14T15:00:20Z"})
                self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-15-HUQOOQ-02','2026-12-15','huqooq-02','READY',NULL,NULL,'h2')")
            return 204, {}

        rep = agent.diagnose_and_recover(self.q, chained_gh, now=now, trigger_event="workflow_dispatch", follow=True, sleep_fn=lambda _: None, poll_seconds=0)
        self.assertEqual([a["workflow"] for a in rep["actions"]], ["phase18-daily-screen.yml", "phase22-daily-release.yml"])
        self.assertEqual(rep["tomorrow_pipeline"]["next_action"], "COMPLETE")
        self.assertEqual(rep["blockers"], [])

    def test_morning_window_bounds_and_no_premature_tomorrow_dispatch(self):
        self.q("INSERT INTO posts VALUES('P2','2026-12-16','iman-04','READY',NULL,NULL,'h2')")
        t_start = dt.datetime(2026, 12, 16, 2, 30, tzinfo=dt.timezone.utc)  # 08:00 IST
        rep1 = agent.diagnose_and_recover(self.q, self.fake_gh(), now=t_start, trigger_event="workflow_run")
        self.assertEqual([a["workflow"] for a in rep1["actions"]], ["phase21-pilot.yml"])
        t_end = dt.datetime(2026, 12, 16, 6, 20, tzinfo=dt.timezone.utc)  # 11:50 IST
        rep2 = agent.diagnose_and_recover(self.q, self.fake_gh(), now=t_end, trigger_event="schedule")
        self.assertEqual([a["workflow"] for a in rep2["actions"]], ["phase21-pilot.yml"])

    def test_backup_render_hold_exhausted_after_local_layout_v3(self):
        self.q("INSERT INTO posts VALUES('P1','2026-12-15','iman-04','PUBLISHED','m1','2026-12-15T02:30:00Z','h1')")
        orig = {"date": "2026-12-16"}
        backup = {"date": "2026-12-16", "topic_id": "akhlaq-01", "replaces_sha256": sha(canonical(orig).encode())}
        bdig = sha(canonical(backup).encode())
        brkey = "PHASE15-2026-12-16-alternate"
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE14-2026-12-16','PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)", [canonical(orig)])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('BACKUP-2026-12-16','DAILY_BACKUP_DRAFT','DRAFT_REVIEW_REQUIRED',?)", [canonical(backup)])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_CRITIC','PROSE_PASS',?)", [brkey, canonical({"draft_sha256": bdig})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_RENDER','HOLD',?)", [brkey, canonical({"draft_sha256": bdig, "reason": "Text overflow at minimum font size: footnotes"})])
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE15_LOCAL_LAYOUT_V3','STARTED',?)", [brkey, canonical({"draft_sha256": bdig})])
        now = dt.datetime(2026, 12, 15, 14, 0, tzinfo=dt.timezone.utc)
        rep = agent.diagnose_and_recover(self.q, self.fake_gh(), now=now)
        self.assertEqual(rep["tomorrow_pipeline"]["next_action"], "HOLD_RENDER_BACKUP_EXHAUSTED")
        self.assertEqual(rep["blockers"][0]["code"], "HOLD_RENDER_BACKUP_EXHAUSTED")
        self.assertEqual(self.dispatches, [])


if __name__ == "__main__":
    unittest.main()

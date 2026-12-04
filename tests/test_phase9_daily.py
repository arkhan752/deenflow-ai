"""Phase 9 offline tests. All media and D1 rows synthetic."""
import copy,datetime as dt,json,sqlite3,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import phase9_daily as p
from phase6_seed_d1 import seed_batches
class Daily(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        for f in ("0001_initial.sql","0002_topic_intelligence.sql","0003_editorial.sql"):self.db.executescript((ROOT/"db/migrations"/f).read_text())
        self.query=lambda sql,params=None:[dict(r) for r in self.db.execute(sql,params or [])]
        seed_batches(p.load_library(),self.query);p.migrate(self.query)
        self.now=dt.datetime(2026,12,4,13,17,tzinfo=dt.timezone.utc)
        self.ref={"ayah":[],"hadith":[]}
        self.review=json.loads((ROOT/"config/phase8_preview_review.json").read_text())
    def tearDown(self):self.db.close()
    def test_next_ist_date(self):
        self.assertEqual(p.target_date(self.now),"2026-12-05")
        self.assertEqual(p.target_date(dt.datetime(2026,12,4,19,0,tzinfo=dt.timezone.utc)),"2026-12-06")
        with self.assertRaises(p.SmokeError):p.target_date(dt.datetime(2026,12,4))
    def test_migration_idempotent(self):p.migrate(self.query)
    def test_daily_plan_and_replay(self):
        a=p.plan(self.query,self.ref,"123-1","a"*40,self.now)
        self.assertEqual(a,p.plan(self.query,self.ref,"123-1","a"*40,self.now))
        self.assertEqual(a["state"],"HOLD")
        self.assertIsNotNone(a["topic_id"])
        self.assertEqual(json.loads(a["gate_report_json"])["ai_calls"],0)
    def test_reference_mismatch(self):
        with self.assertRaises(p.SmokeError):p.plan(self.query,{"ayah":["1:1"],"hadith":[]},"123-1","a"*40,self.now)
    def test_manifest_never_ready(self):
        m=p.manifest("2026-12-05",self.review)
        self.assertFalse(m["publishable"]);self.assertEqual(m["status"],"DRY_RUN")
        self.assertEqual(len(m["slides"]),5)
        for row in m["slides"]:self.assertIn("/test/media/2026-12-05/",row["url"])
        with self.assertRaises(p.SmokeError):p.manifest("2026-02-30",self.review)
    def test_test_lock_idempotent(self):
        p.plan(self.query,self.ref,"123-1","a"*40,self.now)
        m=p.manifest("2026-12-05",self.review)
        p.reserve_test(self.query,"123-1",m);p.reserve_test(self.query,"123-1",m)
        self.assertEqual(self.query("SELECT COUNT(*) AS n FROM dry_run_reservations"),[{"n":1}])
        for table in ("posts","reservations","used_ayahs","used_hadiths"):self.assertEqual(self.query("SELECT COUNT(*) AS n FROM "+table),[{"n":0}])
    def test_conflicting_lock(self):
        p.plan(self.query,self.ref,"123-1","a"*40,self.now)
        m=p.manifest("2026-12-05",self.review);p.reserve_test(self.query,"123-1",m)
        m["slides"][0]["sha256"]="0"*64
        with self.assertRaises(p.SmokeError):p.reserve_test(self.query,"123-1",m)
    def test_no_production_or_wrong_date(self):
        p.plan(self.query,self.ref,"123-1","a"*40,self.now)
        for date,ready in (("2026-12-05",True),("2026-12-06",False)):
            m=p.manifest(date,self.review)
            if ready:m["status"]="READY";m["publishable"]=True
            with self.assertRaises(sqlite3.IntegrityError):p.reserve_test(self.query,"123-1",m)
    def test_invalid_review(self):
        review=copy.deepcopy(self.review);review["slides"][0]="broken"
        with self.assertRaises(p.SmokeError):p.manifest("2026-12-05",review)
    def test_audit_immutable(self):
        p.plan(self.query,self.ref,"123-1","a"*40,self.now)
        with self.assertRaises(sqlite3.IntegrityError):self.query("UPDATE daily_generation_runs SET state='SKIP_POST'")
if __name__=="__main__":unittest.main(verbosity=2)

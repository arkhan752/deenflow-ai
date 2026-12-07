import sys,unittest,datetime as dt,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import phase27_source_discovery as p
from phase27_database import put,queue
from phase27_discovery import discover
from phase27_relevance import triage
from phase27_monitor import summary
from phase27_verification import rights_ok
class Phase27(unittest.TestCase):
    def test_policy(self):
        self.assertEqual(p.settings()["mode"],"CANDIDATE_ONLY")
    def test_discovery_bounded(self):
        cfg=p.settings();cfg["topics"]=cfg["topics"][:1]
        def fetch(url):
            if "categories/list" in url:return [{"id":"134","title":"Prayer","hadeeths_count":"20"}],"hash"
            return {"data":[{"id":"100","title":"Prayer example"},{"id":"101","title":"Prayer example"}]},"hash"
        rows=discover(cfg,dt.date(2026,12,6),set(),{"100"},fetch)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]["hadith_provider_id"],"101")
        self.assertNotIn("title",rows[0])
    def test_relevance_never_approves(self):
        cfg=p.settings();c={"topic_id":"ibadat-01","category_id":"134","ayah_id":"2:43","matched_keywords":["prayer"]}
        self.assertEqual(triage(c,{"canonical_id":"muslim:1"},cfg),"HOLD_QUALIFIED_RELIGIOUS_REVIEW")
        self.assertEqual(triage(c,{},cfg),"HOLD_CANONICAL_REFERENCE")
        self.assertEqual(triage({**c,"category_id":"999"},{"canonical_id":"muslim:1"},cfg),"HOLD_TOPIC_MISMATCH")
    def test_queue_dedup_and_nonpublishable(self):
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE used_ayahs(ayah_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT);")
        def query(sql,params=None):return [dict(x) for x in db.execute(sql,params or [])]
        c={"topic_id":"ibadat-01","ayah_id":"2:43","hadith_provider_id":"101"}
        self.assertTrue(put(query,c,{},"HOLD_SOURCE_VERIFICATION"))
        self.assertFalse(put(query,c,{},"HOLD_SOURCE_VERIFICATION"))
        self.assertFalse(queue(query)[0]["detail"]["publishable"])
        self.assertFalse(put(query,{**c,"topic_id":"ibadat-02","ayah_id":"2:44"},{},"HOLD_SOURCE_VERIFICATION"))
    def test_rights_fail_closed(self):
        self.assertFalse(rights_ok(lambda *args:[]))
    def test_provider_label_never_guesses(self):
        from phase27_provider_evidence import single_label
        ev={"canonical_id":None,"canonical_evidence_status":"HOLD_MISSING_REFERENCE"}
        self.assertEqual(single_label({"muslim:123"},ev),"muslim:123")
        self.assertIsNone(single_label({"muslim:123","bukhari:45"},ev))
        self.assertIsNone(single_label({"muslim:123"},{**ev,"canonical_id":"muslim:124"}))
        self.assertIsNone(single_label({"muslim:123"},{**ev,"canonical_evidence_status":"HOLD_AMBIGUOUS_REFERENCE"}))
    def test_pending_inventory_excludes_resolved(self):
        from phase27_inventory import pending_count
        self.assertEqual(pending_count([{"run_id":"a"},{"run_id":"b"},{"run_id":"c"}],{"a","c"}),1)
        self.assertEqual(pending_count([],{"a"}),0)
    def test_monitor_distinguishes_stock(self):
        self.assertIn("VERIFIED_INVENTORY_BELOW_TARGET",summary({"verified_unused":12,"pending_review":3},3,3,0,30)["warnings"])
if __name__=="__main__":unittest.main()

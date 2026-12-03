"""Offline algorithm and SQLite trigger tests, no scripture or credentials."""
import json,math,sqlite3,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"topics"))
sys.path.insert(0,str(ROOT/"scripts"))
import topic_engine as t
import topic_ai as ai
import phase6_seed_d1 as seed
import phase6_registry_plan as registry

class Selection(unittest.TestCase):
    def setUp(self):self.lib=t.load_library()
    def row(self,topic,date="2026-12-01",p="p"):
        return {"post_id":p,"topic_id":topic["topic_id"],"category":topic["category"],"concept_id":topic["concept_id"],"publish_date":date,"state":"PUBLISHED"}
    def test_library(self):self.assertEqual(len(self.lib),50)
    def test_reproducible(self):
        self.assertEqual(t.select_daily("2026-12-04",self.lib,[],"a",history_complete=True),t.select_daily("2026-12-04",self.lib,[],"a",history_complete=True))
    def test_missing_history(self):self.assertEqual(t.select_daily("2026-12-04",self.lib,[],"a")["status"],"HOLD")
    def test_cooldowns(self):
        item=next(r for r in self.lib if r["concept_id"]=="amanat")
        result=t.select_daily("2026-12-04",self.lib,[self.row(item)],"a",history_complete=True)
        self.assertIn("TOPIC_COOLDOWN",result["rejection_reasons"][item["topic_id"]])
        for r in self.lib:
            if r["concept_id"]=="amanat":self.assertIn("CONCEPT_COOLDOWN",result["rejection_reasons"][r["topic_id"]])
    def test_boundaries(self):
        item=self.lib[0]
        for date,blocked in [("2026-11-20",False),("2026-11-21",True)]:
            r=t.select_daily("2026-12-04",self.lib,[self.row(item,date)],"a",history_complete=True)
            self.assertEqual(item["topic_id"] in r["rejection_reasons"],blocked)
    def test_date_locked(self):
        self.assertEqual(t.select_daily("2026-12-04",self.lib,[self.row(self.lib[0],"2026-12-04")],"a",history_complete=True)["status"],"SKIP_POST")
    def test_category_sequence(self):
        r=t.select_daily("2026-12-04",self.lib,[],"a",history_complete=True,planned_category="ibadat")
        self.assertEqual(r["selected_topic"]["category"],"ibadat")
        self.assertEqual(len(r["candidate_pool"]),10)
    def test_empty_pool(self):
        self.assertEqual(t.select_daily("2026-12-04",self.lib,[],"a",history_complete=True,planned_category="invalid")["status"],"SKIP_POST")
    def test_underused_category(self):
        h=[self.row(self.lib[0])]
        r=t.select_daily("2026-12-04",self.lib,h,"a",history_complete=True)
        weights={v["topic_id"]:v["weight"] for v in r["candidate_pool"]}
        self.assertLess(weights[self.lib[1]["topic_id"]],weights[self.lib[11]["topic_id"]])
    def test_ai_only_eligible(self):
        r=t.select_daily("2026-12-04",self.lib,[],"a",history_complete=True,planned_category="ibadat")
        with self.assertRaises(t.Hold):t.validate_ai_choice(json.dumps({"topic_id":self.lib[0]["topic_id"],"research_objective":"fixture"}),r)
        obj={"topic_id":r["selected_topic"]["topic_id"],"research_objective":"test"}
        self.assertFalse(t.validate_ai_choice(json.dumps(obj),r)["publishable"])
    def test_ai_quota(self):
        with patch.dict("os.environ",{},clear=True),patch.object(ai.cf,"api") as api:
            with self.assertRaises(t.Hold):ai.embeddings(["fixture"])
            api.assert_not_called()
class Gates(unittest.TestCase):
    def test_cosine(self):
        self.assertAlmostEqual(t.cosine([1,0],[0,1]),0)
        self.assertAlmostEqual(t.cosine([1,0],[1,0]),1)
    def test_semantic_thresholds(self):
        for score,status in [(0.90,"REJECT"),(.78,"HOLD"),(.70,"PASS")]:
            h=[{"post_id":"p","model":"m","vector":[score,math.sqrt(1-score**2)]}]
            self.assertEqual(t.semantic_gate([1,0],h,1,"m",True)["status"],status)
    def test_semantic_missing_uncalibrated(self):
        for n,calibrated in [(0,False),(1,True)]:
            self.assertEqual(t.semantic_gate([1,0],[],n,"m",calibrated)["status"],"HOLD")
    def test_semantic_model_mismatch(self):
        h=[{"post_id":"p","model":"other","vector":[1,0]}]
        self.assertEqual(t.semantic_gate([1,0],h,1,"m",True)["status"],"HOLD")
    def test_reference_alias_duplicate(self):
        alias={("s","r"):{"canonical_id":"fixture","status":"VERIFIED","collection_reference":"fixture","evidence_id":"fixture"}}
        opts=dict(history_complete=True,source_verified=True,relevance_verified=True)
        self.assertEqual(t.reference_gate(["1:1"],"s","r",alias,[],["fixture"],**opts)["status"],"REJECT")
        self.assertEqual(t.reference_gate(["1:1"],"s","r",alias,["1:1"],[],**opts)["status"],"REJECT")
        self.assertEqual(t.reference_gate(["1:1"],"s","r",{},[],[],**opts)["status"],"HOLD")
        self.assertEqual(t.reference_gate(["1:1"],"s","r",alias,[],[],**opts)["status"],"PASS")
    def test_reference_requires_verified_relevance(self):
        self.assertEqual(t.reference_gate(["1:1"],"s","r",{},[],[])["status"],"HOLD")
    def test_visual(self):
        h=[{"publish_date":"2026-12-03","visual_sha256":"a"*64}]
        self.assertEqual(t.visual_gate("2026-12-04","a"*64,h,history_complete=True),"REJECT")
        self.assertEqual(t.visual_gate("2026-12-05","a"*64,h,history_complete=True),"PASS")
class Database(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        for f in ("0001_initial.sql","0002_topic_intelligence.sql"):
            self.db.executescript((ROOT/"db/migrations"/f).read_text())
        self.lib=t.load_library()
        self.query=lambda sql,params=None:[dict(r) for r in self.db.execute(sql,params or [])]
        seed.seed_batches(self.lib,self.query)
    def tearDown(self):self.db.close()
    def post(self,p,topic,date,visual="a"*64,meta=True):
        self.db.execute("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key) VALUES(?,?,?,?)",(p,topic["topic_id"],date,p))
        if meta:self.db.execute("INSERT INTO post_topic_metadata VALUES(?,?,?,?,?,?,?,?)",(p,topic["concept_id"],visual,"b"*64,"fixture","[1,0]","PASS","PASS"))
    def reserve(self,p,date):self.db.execute("INSERT INTO reservations(publish_date,post_id) VALUES(?,?)",(date,p))
    def test_registry_seed_no_translation_approval(self):
        registry.seed_registry(self.query)
        registry.seed_registry(self.query)
        self.assertEqual(self.query("SELECT provider,rights_status,roman_script_allowed,commercial_allowed FROM source_registry ORDER BY provider"),[
            {"provider":"HadeethEnc","rights_status":"PENDING","roman_script_allowed":0,"commercial_allowed":0},
            {"provider":"QuranEnc","rights_status":"PENDING","roman_script_allowed":0,"commercial_allowed":0},
            {"provider":"Tanzil","rights_status":"APPROVED","roman_script_allowed":0,"commercial_allowed":0}])
    def test_live_planning_smoke_local(self):
        registry.planning_smoke(self.query)
        registry.planning_smoke(self.query)
        self.assertEqual(self.query("SELECT COUNT(*) AS n FROM topic_selection_runs"),[{"n":1}])
        self.assertEqual(self.query("SELECT COUNT(*) AS n FROM posts"),[{"n":0}])
        self.assertEqual(self.query("SELECT COUNT(*) AS n FROM reservations"),[{"n":0}])
    def test_seed_idempotent(self):
        seed.seed_batches(self.lib,self.query)
        self.assertEqual(self.query("SELECT count(*) AS n FROM topics"),[{"n":50}])
    def test_seed_conflict(self):
        self.db.execute("UPDATE topics SET title='changed' WHERE topic_id=?",(self.lib[0]["topic_id"],))
        with self.assertRaises(seed.SmokeError):seed.seed_batches(self.lib,self.query)
    def test_metadata_required(self):
        self.post("p",self.lib[0],"2026-12-01",meta=False)
        with self.assertRaisesRegex(sqlite3.IntegrityError,"metadata"):self.reserve("p","2026-12-01")
    def test_concept_cooldown(self):
        a,b=[x for x in self.lib if x["concept_id"]=="amanat"]
        self.post("p",a,"2026-12-01");self.reserve("p","2026-12-01")
        self.post("q",b,"2026-12-10","b"*64)
        with self.assertRaisesRegex(sqlite3.IntegrityError,"concept cooldown"):self.reserve("q","2026-12-10")
    def test_consecutive_visual(self):
        self.post("p",self.lib[0],"2026-12-01");self.reserve("p","2026-12-01")
        self.post("q",self.lib[1],"2026-12-02")
        with self.assertRaisesRegex(sqlite3.IntegrityError,"visual duplicate"):self.reserve("q","2026-12-02")
    def test_metadata_immutable(self):
        self.post("p",self.lib[0],"2026-12-01");self.reserve("p","2026-12-01")
        with self.assertRaisesRegex(sqlite3.IntegrityError,"immutable"):self.db.execute("UPDATE post_topic_metadata SET concept_id='changed' WHERE post_id='p'")
    def test_alias_guard(self):
        self.post("p",self.lib[0],"2026-12-01");self.reserve("p","2026-12-01")
        self.db.execute("INSERT INTO source_registry(source_id,provider,edition,source_url,terms_url) VALUES('s','fixture','fixture','https://example.invalid','https://example.invalid')")
        values=("canon","p","s","rec","fixture","صحيح","a"*64)
        with self.assertRaisesRegex(sqlite3.IntegrityError,"alias missing"):self.db.execute("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES(?,?,?,?,?,?,?)",values)
        self.db.execute("INSERT INTO hadith_alias_registry VALUES('s','rec','canon','fixture','evidence','2026-12-01','VERIFIED')")
        self.db.execute("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES(?,?,?,?,?,?,?)",values)
    def test_sql_expected(self):self.assertIn(("trigger","phase6_reservation_gate"),seed.expected_objects())
if __name__=="__main__":unittest.main(verbosity=2)

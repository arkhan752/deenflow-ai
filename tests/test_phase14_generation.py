import sys, unittest, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase14_generation as g
class PrivateGeneration(unittest.TestCase):
    def setUp(self):
        self.seed=g.settings()["candidate_seeds"]["huqooq-04"]
        self.w=g.ce.fixture_writer()
        self.obj={"ayah_id":"4:10","hadith_provider_id":"3331","writer":self.w}
    def test_overnight_resume_does_not_charge_next_day(self):
        import datetime as dt
        now=dt.datetime(2026,12,26,19,26,tzinfo=dt.timezone.utc)
        self.assertTrue(g.defer_next_generation(now,"2026-12-28"))
        self.assertFalse(g.defer_next_generation(now,"2026-12-27"))
        self.assertFalse(g.defer_next_generation(dt.datetime(2026,12,27,6,30,tzinfo=dt.timezone.utc),"2026-12-28"))

    def test_fixed_candidate_and_schema(self):
        a,h,w=g.proposal(self.obj,self.seed)
        self.assertEqual((a,h),("4:10","3331"))
        for patch in ({"ayah_id":"2:153"},{"hadith_provider_id":"3298"},{"publishable":True}):
            with self.assertRaises(Exception):g.proposal({**self.obj,**patch},self.seed)
    def test_reject_ai_citation(self):
        w={**self.w,"caption":"Surah 2:153"}
        with self.assertRaises(Exception):g.proposal({**self.obj,"writer":w},self.seed)
    def test_metadata_exact(self):
        a="4:10";hid="3331"
        q={"id":a,"arabic":"fixture A","urdu":"fixture U","source_notice":"notice","version":"v1"}
        h={"id":hid,"urdu":"fixture H","source_notice":"notice","version":"v2","grade":"صحيح","reference":"البخاري 2766","attribution":"fixture"}
        for r,fields in ((q,("arabic","urdu")),(h,("urdu",))):
            for f in fields:r[f+"_sha256"]=g.sha(r[f].encode())
        result=g.metadata(q,h,a,hid,self.seed)
        self.assertEqual(result["canonical_candidate"],"bukhari:2766")
        self.assertNotIn("urdu",result)
        for patch in ({"grade":"ضعيف"},{"urdu":"altered"},{"reference":"البخاري 111"}):
            with self.assertRaises(Exception):g.metadata(q,{**h,**patch},a,hid,self.seed)
    def test_duplicate_lock_prevents_ai(self):
        calls=[]
        def query(sql,params=None):
            calls.append(sql)
            return []
        g.generate(query,{"topic_id":"huqooq-04"},"2026-12-06",budget=lambda *args:self.fail("no AI on failed lock"))
        self.assertEqual(len(calls),3)
    def test_seed_recovery_requires_zero_admissions(self):
        self.assertTrue(g.fallback_allowed(lambda *a:[{"n":0}],"2026-12-06",self.seed))
        self.assertFalse(g.fallback_allowed(lambda *a:[{"n":1}],"2026-12-06",self.seed))
        self.assertFalse(g.fallback_allowed(lambda *a:[{"n":0}],"2026-12-06",None))
        w=self.seed["fallback_writer"]
        self.assertEqual(g.proposal({"ayah_id":"4:10","hadith_provider_id":"3331","writer":w},self.seed)[0],"4:10")
    def test_private_policy(self):
        c=g.settings()
        self.assertFalse(c["publishable"]);self.assertFalse(c["paid_fallback"]);self.assertFalse(c["source_text_to_ai"])
    def test_verified_library_filters_used_revoked_and_unknown_pairs(self):
        from phase23_source_library import eligible_topics
        seeds=g.settings()["candidate_seeds"]
        def query(sql,params=None):
            if "hadith_alias_registry" in sql:
                return [{"source_record_id":seeds[k]["hadith_provider_id"],"canonical_id":seeds[k]["canonical_id"],"status":status} for k,status in [("akhlaq-01","VERIFIED"),("iman-07","VERIFIED"),("huqooq-05","REVOKED"),("akhlaq-10","VERIFIED")]]
            if "used_ayahs" in sql:return [{"ayah_id":seeds["iman-07"]["ayah_id"]}]
            if "used_hadiths" in sql:return [{"source_record_id":"other","canonical_id":seeds["akhlaq-10"]["canonical_id"]}]
            self.fail("unexpected query")
        self.assertEqual(eligible_topics(query,seeds),{"akhlaq-01"})
    def test_model_json_extracts_single_wrapped_object_and_rejects_multiple(self):
        obj={"ayah_id":"4:10","hadith_provider_id":"3331","writer":self.w}
        wrapped={"response":"Sure, here is the JSON:\n```json\n"+g.canonical(obj)+"\n```\nHope that helps."}
        self.assertEqual(g.model_json(wrapped),obj)
        ambiguous={"response":g.canonical(obj)+" "+g.canonical({**obj,"ayah_id":"2:153"})}
        with self.assertRaises(g.ce.EditorialError):
            g.model_json(ambiguous)
    def test_generate_recovers_writer_editorial_hold_via_validated_seed(self):
        import sqlite3
        from unittest.mock import patch
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE posts(post_id TEXT,publish_date TEXT,state TEXT);CREATE TABLE used_ayahs(ayah_id TEXT,post_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT,post_id TEXT);CREATE TABLE hadith_alias_registry(source_id TEXT,source_record_id TEXT,canonical_id TEXT,collection_reference TEXT,status TEXT);")
        date="2026-12-15";key="PHASE14-"+date
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE9_AI_ADMISSION','ADMITTED',?)",["ADMIT-1",g.canonical({"post_date":date,"role":"writer"})])
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'HOLD',?)",[key,g.STAGE,g.canonical({"date":date,"topic_id":"huqooq-04","failed_stage":"WRITER","reason":"EditorialError"})])
        db.commit()
        q=lambda sql,params=None:[dict(x) for x in db.execute(sql,params or [])]
        with patch.object(g,"quran",return_value={"id":"4:10","arabic":"A","arabic_sha256":g.sha(b"A"),"urdu":"U","urdu_sha256":g.sha(b"U"),"source_notice":"qn","version":"v1"}), \
             patch.object(g,"hadith",return_value={"id":"3331","urdu":"H","urdu_sha256":g.sha(b"H"),"source_notice":"hn","version":"v2","grade":"صحيح","reference":"البخاري 2766","attribution":"attr"}):
            ok=g.generate(q,{"topic_id":"huqooq-04"},"2026-12-15",budget=lambda *a:self.fail("validated-seed must not call AI"),qfetch=g.quran,hfetch=g.hadith,selected_seed=self.seed)
        self.assertTrue(ok)
        rows=[dict(x) for x in db.execute("SELECT run_id,outcome FROM execution_logs ORDER BY log_id").fetchall()]
        db.close()
        self.assertEqual(rows[-1],{"run_id":"PHASE14-2026-12-15-validated-seed","outcome":"DRAFT_REVIEW_REQUIRED"})
    def test_recover_with_curated_stock_recovers_dynamic_hold(self):
        import json, sqlite3
        from unittest.mock import patch
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE topics(topic_id TEXT,enabled INTEGER);CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT,manifest_sha256 TEXT);CREATE TABLE reservations(post_id TEXT,state TEXT,manifest_sha256 TEXT);CREATE TABLE used_ayahs(ayah_id TEXT,post_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT,post_id TEXT);CREATE TABLE hadith_alias_registry(source_id TEXT,source_record_id TEXT,canonical_id TEXT,collection_reference TEXT,status TEXT);")
        for r in json.loads((g.ROOT/"data/topics/seed_topics.json").read_text(encoding="utf-8"))["topics"]:
            db.execute("INSERT INTO topics VALUES(?,1)",[r["topic_id"]])
        db.execute("INSERT INTO hadith_alias_registry VALUES('hadeethenc-urdu-v1.36.0',?,?,?,'VERIFIED')",[self.seed["hadith_provider_id"],self.seed["canonical_id"],self.seed["collection_reference"]])
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE14-2026-12-15',?,'HOLD',?)",[g.STAGE,g.canonical({"date":"2026-12-15","topic_id":"akhlaq-07","failed_stage":"WRITER","reason":"EditorialError"})])
        db.commit()
        q=lambda sql,params=None:[dict(x) for x in db.execute(sql,params or [])]
        with patch("phase27_approved.available_pairs",return_value=[("huqooq-04",self.seed)]), \
             patch.object(g,"quran",return_value={"id":"4:10","arabic":"A","arabic_sha256":g.sha(b"A"),"urdu":"U","urdu_sha256":g.sha(b"U"),"source_notice":"qn","version":"v1"}), \
             patch.object(g,"hadith",return_value={"id":"3331","urdu":"H","urdu_sha256":g.sha(b"H"),"source_notice":"hn","version":"v2","grade":"صحيح","reference":"البخاري 2766","attribution":"attr"}):
            ok=g.recover_with_curated_stock(q,"2026-12-15","akhlaq-07",lambda *a:self.fail("fallback must use validated prose"))
        self.assertTrue(ok)
        rows=[dict(x) for x in db.execute("SELECT run_id,outcome FROM execution_logs WHERE run_id='PHASE14-2026-12-15-fallback'").fetchall()]
        db.close()
        self.assertEqual(rows[-1],{"run_id":"PHASE14-2026-12-15-fallback","outcome":"DRAFT_REVIEW_REQUIRED"})
if __name__=="__main__":unittest.main()

"""Independent Phase 30 integration/fault tests. All writes are isolated in-memory SQLite."""
import copy,datetime as dt,json,sqlite3,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import phase30_qa as qa
import phase29_direct_approval as p
from phase27_approved import approved_pairs,seed_for_draft
from phase9_budget import claim
from phase9_daily import SmokeError

class ProductionApprovalRecovery(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE used_ayahs(ayah_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT);CREATE TABLE hadith_alias_registry(source_id TEXT,source_record_id TEXT,canonical_id TEXT,collection_reference TEXT,evidence_id TEXT,reviewed_at TEXT,status TEXT,PRIMARY KEY(source_id,source_record_id));CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER);")
        for sid in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):self.q("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0)",[sid])
        self.key="SOURCE27-"+"b"*32
        self.c={"topic_id":"ibadat-03","ayah_id":"1:2","hadith_provider_id":"900002"}
        self.ev={"canonical_id":"muslim:999999","canonical_evidence_status":"EXPLICIT_SINGLE_REFERENCE","source_metadata":{"ayah_id":"1:2","hadith_provider_id":"900002","grade":"SAHIH_SOURCE_METADATA","quran_arabic_sha256":"a"*64,"hadith_urdu_sha256":"b"*64}}
        self.proof={"method":p.VERSION,"verification_sha256":p.digest(self.ev),"quran_arabic_sha256":"a"*64,"hadith_arabic_sha256":"c"*64,"hadith_urdu_sha256":"b"*64,"local_signals":{"quran_topic_signal":True,"hadith_topic_signal":True},"full_explicit_quote":True,"qualified_religious_review":False}
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE27_SOURCE_CANDIDATE','HOLD_QUALIFIED_RELIGIOUS_REVIEW',?)",[self.key,p.canonical({"candidate":self.c,"evidence":self.ev,"publishable":False})])
    def tearDown(self):self.db.close()
    def q(self,sql,params=None):return [dict(r) for r in self.db.execute(sql,params or [])]
    def prove(self,*args):return self.c,self.ev,self.proof
    def test_missed_does_not_skip_tomorrow_verification(self):
        row={"publish_date":"2026-12-08","post_id":"next","state":"READY"}
        def query(sql,params=None):
            return [row] if "ORDER BY publish_date" in sql else []
        now=dt.datetime(2026,12,7,12,tzinfo=dt.timezone.utc)
        with patch.object(qa,"policy"),patch.object(qa,"launch_qualified",return_value=True):
            with self.assertRaisesRegex(SmokeError,"READY_GATE_BINDING"):
                qa.publication(query,now,lambda q,d:(None,None))
            rep=qa.publication(query,now,lambda q,d:({**row,"gates":dict.fromkeys(qa.GATES,"PASS")},None))
            self.assertTrue(rep["delivery_missed"])
            self.assertEqual(rep["verified_ready_dates"],["2026-12-08"])

    def test_real_admission_path_with_fixture_proof(self):
        self.assertEqual(approved_pairs(self.q),[])
        seed=p.admit(self.q,self.key,prove_fn=self.prove)
        self.assertEqual(approved_pairs(self.q),[("ibadat-03",seed)])
        draft={"topic_id":"ibadat-03","source_pair_origin":self.key,"source_metadata":seed["verified_source_metadata"]}
        self.assertEqual(seed_for_draft(self.q,{},draft),seed)
        with self.assertRaises(SmokeError):p.admit(self.q,self.key,prove_fn=self.prove)
        self.assertEqual(len(self.q("SELECT * FROM hadith_alias_registry")),1)
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'REVOKED','{}')",[self.key,p.STAGE])
        self.assertEqual(approved_pairs(self.q),[])
        with self.assertRaises(SmokeError):seed_for_draft(self.q,{},draft)
    def test_interrupted_write_recovers_without_duplicate(self):
        def interrupted(sql,params=None):
            if sql.startswith("INSERT INTO execution_logs") and params[1]==p.STAGE:raise RuntimeError("fixture interruption")
            return self.q(sql,params)
        with self.assertRaises(RuntimeError):p.admit(interrupted,self.key,prove_fn=self.prove)
        self.assertEqual(approved_pairs(self.q),[])
        self.assertEqual(len(self.q("SELECT * FROM hadith_alias_registry")),1)
        seed=p.admit(self.q,self.key,prove_fn=self.prove)
        self.assertEqual(approved_pairs(self.q),[("ibadat-03",seed)])
        self.assertEqual(len(self.q("SELECT * FROM hadith_alias_registry")),1)
    def test_changed_proof_after_interruption_is_held(self):
        def interrupted(sql,params=None):
            if sql.startswith("INSERT INTO execution_logs") and params[1]==p.STAGE:raise RuntimeError("fixture interruption")
            return self.q(sql,params)
        with self.assertRaises(RuntimeError):p.admit(interrupted,self.key,prove_fn=self.prove)
        self.proof={**self.proof,"hadith_arabic_sha256":"d"*64}
        with self.assertRaises(SmokeError):p.admit(self.q,self.key,prove_fn=self.prove)
        self.assertEqual(approved_pairs(self.q),[])
    def test_tampered_receipt_and_rights_denied(self):
        p.admit(self.q,self.key,prove_fn=self.prove)
        rows=self.q("SELECT detail FROM execution_logs WHERE stage=?",[p.STAGE])
        bad=json.loads(rows[0]["detail"]);bad["proof"]["full_explicit_quote"]=False
        self.q("UPDATE execution_logs SET detail=? WHERE stage=?",[p.canonical(bad),p.STAGE])
        with self.assertRaises(SmokeError):approved_pairs(self.q)
        self.q("UPDATE source_registry SET social_media_allowed=0")
        with self.assertRaises(SmokeError):approved_pairs(self.q)
    def test_unapproved_candidate_cannot_enter_on_false_proof(self):
        self.proof={**self.proof,"full_explicit_quote":False}
        with self.assertRaises(SmokeError):p.admit(self.q,self.key,prove_fn=self.prove)
        self.assertEqual(approved_pairs(self.q),[])
        self.assertEqual(self.q("SELECT * FROM hadith_alias_registry"),[])

class QAControls(unittest.TestCase):
    def test_read_only_rejects_writes_and_multiple_statements(self):
        q=qa.read_only(lambda sql,params: [{"ok":1}])
        self.assertEqual(q("SELECT 1"),[{"ok":1}])
        for sql in ("UPDATE posts SET state='READY'","INSERT INTO posts VALUES(1)","DELETE FROM posts","SELECT 1; DELETE FROM posts","PRAGMA writable_schema=1"):
            with self.assertRaises(SmokeError):q(sql)
    def test_budget_detects_role_overrun(self):
        now=dt.datetime(2026,12,7,9,tzinfo=dt.timezone.utc)
        with self.assertRaises(SmokeError):qa.budget(lambda *a:[{"role":"source_review","day":"2026-12-07","n":2}],now)
    def test_budget_detects_cap(self):
        now=dt.datetime(2026,12,7,9,tzinfo=dt.timezone.utc)
        def query(sql,params):return [{"n":1,"neurons":7501,"malformed":0}] if "COALESCE" in sql else [{"role":"writer","day":"2026-12-07","n":1}]
        with self.assertRaises(SmokeError):qa.budget(query,now)
    def test_uncertain_post_blocks_verification(self):
        with patch.object(qa,"policy"),patch.object(qa,"launch_qualified",return_value=True):
            with self.assertRaises(SmokeError):qa.publication(lambda *a:[{"post_id":"fixture"}],dt.datetime.now(dt.timezone.utc))
    def test_no_ready_after_cutoff(self):
        with patch.object(qa,"policy"),patch.object(qa,"launch_qualified",return_value=True):
            with self.assertRaises(SmokeError):qa.publication(lambda *a:[],dt.datetime(2026,12,7,18,tzinfo=dt.timezone.utc))
    def test_errors_do_not_become_green_or_certified(self):
        with patch.object(qa,"uniqueness",side_effect=SmokeError("FIXTURE_FAIL")),patch.object(qa,"budget",return_value={}),patch.object(qa,"sources",return_value={}),patch.object(qa,"publication",return_value={}),patch.object(qa,"semantic_readiness",return_value={}):
            r=qa.run(lambda *a:[],dt.datetime.now(dt.timezone.utc))
        self.assertEqual(r["status"],"FAIL");self.assertFalse(r["full_production_certification"]);self.assertFalse(r["production_writes"])
if __name__=="__main__":unittest.main()

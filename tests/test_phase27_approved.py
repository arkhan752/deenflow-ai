import datetime as dt,json,sys,unittest,sqlite3
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase27_source_discovery
from phase27_approved import *
from phase27_verification import canonical_candidates
from phase27_review_intake import admit
class Dynamic(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE used_ayahs(ayah_id TEXT,post_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT,post_id TEXT);CREATE TABLE hadith_alias_registry(source_id TEXT,source_record_id TEXT,canonical_id TEXT,collection_reference TEXT,evidence_id TEXT,reviewed_at TEXT,status TEXT,PRIMARY KEY(source_id,source_record_id));CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER);")
        for s in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):self.q("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0)",[s])
        self.key="SOURCE27-"+"a"*32
        self.c={"topic_id":"ibadat-01","ayah_id":"2:43","hadith_provider_id":"900001"}
        self.ev={"canonical_id":"muslim:123","canonical_evidence_status":"EXPLICIT_SINGLE_REFERENCE","source_metadata":{"ayah_id":"2:43","hadith_provider_id":"900001","grade":"SAHIH_SOURCE_METADATA","canonical_candidate":None}}
        self.review={"candidate_run_id":self.key,"verification_sha256":digest(self.ev),"decision":"APPROVED","reviewer_id":"fixture-only","reviewed_at":"2026-01-01T00:00:00Z","canonical_id":"muslim:123","relationship_kind":"THEMATIC","reviewed_brief":"Original fixture review only.","evidence_links":["https://quran.com/2/43","https://hadeethenc.com/ar/browse/hadith/900001"]}
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE27_SOURCE_CANDIDATE','HOLD_QUALIFIED_RELIGIOUS_REVIEW',?)",[self.key,canonical({"candidate":self.c,"evidence":self.ev,"publishable":False})])
    def q(self,sql,params=None):return [dict(x) for x in self.db.execute(sql,params or [])]
    def test_canonical_parser(self):
        self.assertEqual(canonical_candidates("رواه مسلم"),set())
        self.assertEqual(canonical_candidates("مسلم: ١٢٣"),{"muslim:123"})
        self.assertEqual(canonical_candidates("البخاري 123 ومسلم: 456"),{"bukhari:123","muslim:456"})
        self.assertEqual(canonical_candidates("مسلم 1/23"),set())
    def test_unapproved_never_selected(self):
        self.assertEqual(available_pairs(self.q,{}),[])
        with self.assertRaises(Exception):admit(self.q,{**self.review,"verification_sha256":"wrong"},lambda *a:self.ev)
        self.assertEqual(available_pairs(self.q,{}),[])
    def test_explicit_review_then_exact_binding_and_revoke(self):
        s=admit(self.q,self.review,lambda *a:self.ev)
        self.assertEqual(available_pairs(self.q,{}),[("ibadat-01",s)])
        d={"topic_id":"ibadat-01","source_metadata":s["verified_source_metadata"],"source_pair_origin":self.key}
        self.assertEqual(seed_for_draft(self.q,{},d),s)
        with self.assertRaises(Exception):seed_for_draft(self.q,{},dict(d,source_metadata={**d["source_metadata"],"ayah_id":"2:44"}))
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'REVOKED','{}')",[self.key,STAGE])
        self.assertEqual(available_pairs(self.q,{}),[])
        with self.assertRaises(Exception):seed_for_draft(self.q,{},d)
    def test_source_changed_cannot_admit(self):
        with self.assertRaises(Exception):admit(self.q,self.review,lambda *a:{})
    def test_external_review_requires_third_evidence_link(self):
        ev={**self.ev,"canonical_evidence_status":"EXTERNAL_COLLECTION_REVIEW_REQUIRED","collection_url":"https://sunnah.com/muslim:123","attribution_sha256":"a"*64}
        review={**self.review,"verification_sha256":digest(ev)}
        with self.assertRaises(Exception):make_seed(self.c,ev,review,self.key)
        review["evidence_links"]=[*review["evidence_links"],ev["collection_url"]]
        seed=make_seed(self.c,ev,review,self.key)
        self.assertEqual(seed["reference_method"],"REVIEWED_EXTERNAL_COLLECTION")
        self.assertEqual(seed["attribution_sha256"],"a"*64)
    def test_all_topic_mappings(self):
        cfg=phase27_source_discovery.settings()
        from topic_engine import load_library
        self.assertEqual({r["topic_id"] for r in cfg["topics"]},{r["topic_id"] for r in load_library()})
    def test_certification_rejects_mismatched_date_draft(self):
        import phase27_certification as cert
        repo_root=Path(__file__).resolve().parents[1]
        self.db.executescript("CREATE TABLE topics(topic_id TEXT,enabled INTEGER);CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT,manifest_sha256 TEXT);")
        for r in json.loads((repo_root/"data/topics/seed_topics.json").read_text(encoding="utf-8"))["topics"]:
            self.q("INSERT INTO topics VALUES(?,1)",[r["topic_id"]])
        s=admit(self.q,self.review,lambda *a:self.ev)
        # Seed post on same date as an unrelated PHASE14 dynamic draft must NOT certify dynamic publication.
        self.q("INSERT INTO posts VALUES('POST-SEED-1','2026-12-08','iman-09','PUBLISHED','12345','2026-12-08T04:00:00Z','sha1')")
        self.q("INSERT INTO used_ayahs(ayah_id,post_id) VALUES('98:5','POST-SEED-1')")
        self.q("INSERT INTO used_hadiths(source_record_id,canonical_id,post_id) VALUES('4560','bukhari:1','POST-SEED-1')")
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('PHASE14-2026-12-08','PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",[canonical({"date":"2026-12-08","topic_id":"ibadat-01","source_pair_origin":self.key,"source_metadata":s["verified_source_metadata"]})])
        out=cert.audit(self.q)
        self.assertFalse(out["checks"]["actual_dynamic_approved_pair_publication"])
        self.assertEqual(out["dynamic_live_post_count"],0)
    def test_certification_accepts_dynamic_backup_draft_publication(self):
        import phase27_certification as cert
        repo_root=Path(__file__).resolve().parents[1]
        self.db.executescript("CREATE TABLE topics(topic_id TEXT,enabled INTEGER);CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT,manifest_sha256 TEXT);")
        for r in json.loads((repo_root/"data/topics/seed_topics.json").read_text(encoding="utf-8"))["topics"]:
            self.q("INSERT INTO topics VALUES(?,1)",[r["topic_id"]])
        s=admit(self.q,self.review,lambda *a:self.ev)
        self.q("INSERT INTO posts VALUES('SUPERVISED-2026-12-11-IBADAT-01','2026-12-11','ibadat-01','PUBLISHED','12346','2026-12-11T02:32:00Z','sha2')")
        self.q("INSERT INTO used_ayahs(ayah_id,post_id) VALUES('2:43','SUPERVISED-2026-12-11-IBADAT-01')")
        self.q("INSERT INTO used_hadiths(source_record_id,canonical_id,post_id) VALUES('900001','muslim:123','SUPERVISED-2026-12-11-IBADAT-01')")
        self.q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES('BACKUP-2026-12-11','DAILY_BACKUP_DRAFT','DRAFT_REVIEW_REQUIRED',?)",[canonical({"date":"2026-12-11","topic_id":"ibadat-01","source_pair_origin":self.key,"source_metadata":s["verified_source_metadata"]})])
        out=cert.audit(self.q)
        self.assertTrue(out["checks"]["actual_dynamic_approved_pair_publication"])
        self.assertEqual(out["dynamic_live_post_count"],1)
if __name__=="__main__":unittest.main()

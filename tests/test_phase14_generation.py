import sys, unittest, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase14_generation as g
class PrivateGeneration(unittest.TestCase):
    def setUp(self):
        self.seed=g.settings()["candidate_seeds"]["huqooq-04"]
        self.w=g.ce.fixture_writer()
        self.obj={"ayah_id":"4:10","hadith_provider_id":"3331","writer":self.w}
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
if __name__=="__main__":unittest.main()

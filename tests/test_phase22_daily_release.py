import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase22_daily_release as p
class Approval(unittest.TestCase):
    def fixture(self):
        return {"date":"2026-12-07","owner_attested":True,"independent_review_attested":True,"visual_review_attested":True,"caption_review_delegated":True,"hosting_authorized":True,"release_authorized":True,"scope":"EXACT_DAILY_SUPERVISED_REVIEW","owner_statement":"fixture only","relationship_brief":"fixture","relationship_kind":"DIRECT","draft_sha256":"a"*64,"archive_sha256":"b"*64,"caption_sha256":"c"*64,"slides":[{"position":i,"sha256":"d"*64} for i in range(1,7)],"artifact_run_id":123,"canonical_id":"bukhari:1","relationship_evidence_links":["https://example.com/a","https://example.com/b"]}
    def test_alternate_after_denied_primary_admission(self):
        import json
        date="2026-12-28"
        draft={"replaces_sha256":"9"*64}
        roles={"backup_critic":1,"writer":1,"image":1,"embedding":1}
        evidence={"draft_sha256":"9"*64,"reason":"Budget admission denied or ticket already consumed"}
        def query(sql,params):
            self.assertEqual(params,["PHASE15-"+date])
            return [{"detail":json.dumps(evidence)}]
        p.validate_release_budget(query,date,draft,roles)
        for change in ({"backup_critic":0},{"backup_critic":2},{"critic":2},{"embedding":7},{"image":2},{"writer":2}):
            with self.assertRaises(p.SmokeError):
                p.validate_release_budget(query,date,draft,{**roles,**change})
        with self.assertRaises(p.SmokeError):
            p.validate_release_budget(query,date,{},{"image":1})
        with self.assertRaises(p.SmokeError):
            p.validate_release_budget(lambda *_:[],date,draft,roles)
        for field in ("reason","draft_sha256"):
            with self.assertRaises(p.SmokeError):
                p.validate_release_budget(lambda *_:[{"detail":json.dumps({**evidence,field:"invalid"})}],date,draft,roles)

    def test_local_render_requires_provenance_when_image_not_admitted(self):
        local={"background_mode":"LOCAL_GRADIENT_V1"}
        p.validate_release_budget(None,"date",{},{"critic":1},local)
        for roles,render in (({"critic":1},{}),({"critic":1,"image":2},local),({},local)):
            with self.assertRaises(p.SmokeError):
                p.validate_release_budget(None,"date",{},roles,render)

    def test_exact_approval(self):
        a=self.fixture()
        self.assertEqual(p.approval(a,a["date"]),a)
        for key,value in (("independent_review_attested",False),("caption_sha256","bad"),("date","2026-12-08"),("release_authorized",False),("artifact_run_id",0)):
            with self.assertRaises(p.SmokeError):p.approval({**a,key:value},"2026-12-07")
    def test_no_blanket_approval(self):
        with self.assertRaises(p.SmokeError):p.approval({},"2026-12-07")
    def test_plan_business_hold_is_eligible_false_not_error(self):
        import os,tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            out=os.path.join(tmp,"out.txt");open(out,"w").close()
            with patch.dict("os.environ",{"GITHUB_OUTPUT":out}),patch.object(sys,"argv",["prog","plan"]),patch.object(p,"next_date",return_value="2026-12-12"),patch.object(p,"load",return_value=None),patch.object(p,"secret",return_value="tok"),patch.object(p,"find_db",return_value="db"),patch.object(p,"remote",side_effect=lambda *a,**kw:[]),patch.object(p,"automatic_approval",side_effect=p.SmokeError("NO_VERIFIED_RELATIONSHIP_BRIEF")):
                p.main()
            self.assertEqual(open(out).read(),"eligible=false\n")
    def test_context_allows_recovery_embedding_budget_up_to_limits(self):
        import json
        from unittest.mock import patch
        from phase9_budget import LIMITS
        from phase9_daily import canonical, sha
        a=self.fixture()
        draft={"date":"2026-12-09","topic_id":"akhlaq-06","replaces_sha256":"9"*64,"writer":{"caption":"Aajizi aur insaf behtar rawaiya hai.","actions":["a","b","c"],"alt_text":["1","2","3","4","5"],"cta":"Amal karein","hashtags":[],"introduction":"Intro","status":"DRAFT","title":"Title","understanding":"Samajh"},"source_metadata":{"ayah_id":"31:18","hadith_provider_id":"5497","canonical_candidate":"muslim:2865"},"alias_status":"VERIFIED"}
        digest=sha(canonical(draft).encode())
        q={"id":"31:18","arabic":"A","urdu":"U","footnotes":"","source_notice":"QN","version":"1.1.3"}
        h={"id":"5497","urdu":"H","reference":"Ref","grade":"صحيح","source_notice":"HN","version":"v1.36.0"}
        notice=q["source_notice"].encode()+b"\n\n"+h["source_notice"].encode()+b"\n\n"+b"TZ"
        cap="Aajizi aur insaf behtar rawaiya hai.\n\nQuran 31:18 | Sahih Muslim 2865"
        a.update(date="2026-12-09",draft_sha256=digest,caption_sha256=sha(cap.encode()),canonical_id="muslim:2865",display_reference="Sahih Muslim 2865")
        sem={"draft_sha256":digest,"model":"@cf/baai/bge-m3","benchmark_sha256":"2fbc35d0c910bf79b7f52c6ef6de08d93a918c57218d207facc99206d86f0c3d","decision":"PASS","history_ids":[],"embedding":[1.0]}
        render={"draft_sha256":digest,"archive_sha256":"b"*64,"automatic_regeneration":False,"slides":[{"position":1,"sha256":"d"*64,"dimensions":[1080,1350]},{"position":2,"sha256":"d"*64,"dimensions":[1080,1350],"evidence_fields":["arabic","urdu"]},{"position":3,"sha256":"d"*64,"dimensions":[1080,1350],"evidence_fields":["urdu","reference","grade"]},{"position":4,"sha256":"d"*64,"dimensions":[1080,1350]},{"position":5,"sha256":"d"*64,"dimensions":[1080,1350]},{"position":6,"sha256":"d"*64,"dimensions":[1080,1350],"notice_sha256":sha(notice)}]}
        critic={"draft_sha256":digest,"critic_result":{"decision":"PASS","checks":{"ok":True},"issues":[]}}
        def fake_query(sql,params=None):
            if "FROM posts" in sql:return []
            if "PHASE15_CRITIC" in sql:return [{"detail":json.dumps(critic)}]
            if "PHASE15_RENDER" in sql:return [{"detail":json.dumps(render)}]
            if "FROM hadith_alias_registry" in sql:return [{"canonical_id":"muslim:2865","collection_reference":"Sahih Muslim 2865","status":"VERIFIED","evidence_id":"ev"}]
            if "FROM used_" in sql:return []
            if "FROM source_registry" in sql:return [{"rights_status":"APPROVED","social_media_allowed":1,"commercial_allowed":0,"roman_script_allowed":0,"source_version":"1.1" if params[0]=="tanzil-uthmani-1.1" else ("1.1.3" if "quranenc" in params[0] else "v1.36.0")}]
            if "PHASE18_DAILY_SEMANTIC" in sql:return [{"detail":json.dumps(sem)}]
            if "GROUP BY role" in sql:return [{"role":"image","n":1},{"role":"critic","n":1},{"role":"backup_critic","n":1},{"role":"writer","n":1},{"role":"embedding","n":LIMITS["embedding"]}]
            return []
        import phase28_memory
        with patch.object(p,"policy"),patch.object(p,"load_candidate",return_value=(draft,digest)),patch.object(p,"exact_sources",return_value=(q,h)),patch.object(p,"tanzil_notice",return_value=b"TZ"),patch.object(p,"history",return_value=[]),patch.object(p,"validate_vectors",return_value=[[1.0]]),patch("phase27_approved.seed_for_draft",return_value=None),patch.object(phase28_memory,"recheck",return_value="PASS"):
            out=p.context(fake_query,"2026-12-09",a)
        self.assertEqual(out[6]["caption"],cap)
if __name__=="__main__":unittest.main()

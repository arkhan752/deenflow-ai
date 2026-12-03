"""Phase 7 synthetic and regression checks; no real religious content."""
import copy,json,sqlite3,sys,unittest,os
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","editorial","scripts","topics"):
    sys.path.insert(0,str(ROOT/folder))
import content_engine as c
import editorial_ai as ai
import draft_store as store
import phase7_d1 as d1
import semantic_calibration as calibration
class Engine(unittest.TestCase):
    def setUp(self):self.e=c.fixture();self.w=c.fixture_writer()
    def test_exact_five_slides(self):
        d=c.assemble(self.e,self.w,synthetic=True)
        self.assertEqual([s["position"] for s in d["slides"]],list(range(1,6)))
        self.assertEqual(d["slides"][1]["record"],self.e["quran"])
        self.assertEqual(d["slides"][2]["record"],self.e["hadith"])
        self.assertFalse(d["publishable"])
        self.assertEqual(c.verify_draft(self.e,self.w,d,synthetic=True),c.digest(d))
    def test_codepoint_mutation(self):
        d=c.assemble(self.e,self.w,synthetic=True)
        d["slides"][1]["record"]["urdu"]+=" "
        with self.assertRaises(c.EditorialError):c.verify_draft(self.e,self.w,d,synthetic=True)
    def test_source_hash_mismatch(self):
        self.e["quran"]["arabic"]+="!"
        with self.assertRaises(c.EditorialError):c.assemble(self.e,self.w,synthetic=True)
    def test_writer_cannot_supply_quotes(self):
        self.w["quran"]="fake"
        with self.assertRaises(c.EditorialError):c.validate_writer(self.w)
    def test_writer_reject(self):
        with self.assertRaises(c.EditorialError):c.validate_writer({"status":"REJECT"})
    def test_bad_actions(self):
        for actions in (["One"],["A","A","A"],["A","B","\u0928\u092e\u0938\u094d\u0924\u0947"]):
            with self.subTest(actions=actions):
                w=copy.deepcopy(self.w);w["actions"]=actions
                with self.assertRaises(c.EditorialError):c.validate_writer(w)
    def test_editorial_typography_only(self):
        self.w["title"]="Waqt\u2014pabandi"
        self.w["introduction"]="Aaj\u2019s fixture."
        validated=c.validate_writer(self.w)
        self.assertEqual(validated["title"],"Waqt-pabandi")
        self.assertEqual(validated["introduction"],"Aaj's fixture.")
        self.assertEqual(self.w["title"],"Waqt\u2014pabandi")
        self.assertEqual(c.assemble(self.e,validated,synthetic=True)["slides"][1]["record"],self.e["quran"])
    def test_field_specific_error(self):
        self.w["title"]="\u0928"
        with self.assertRaisesRegex(c.EditorialError,"field: title"):c.validate_writer(self.w)
    def test_bad_language_and_ads(self):
        for title in ("\u0627\u0631\u062f\u0648","Buy now","www.example.com","A"*81):
            w=copy.deepcopy(self.w);w["title"]=title
            with self.assertRaises(c.EditorialError):c.validate_writer(w)
    def test_invalid_alt_and_tags(self):
        w=copy.deepcopy(self.w);w["alt_text"]=["A"]
        with self.assertRaises(c.EditorialError):c.validate_writer(w)
        w=copy.deepcopy(self.w);w["hashtags"]=["#x","#y","#z"]
        with self.assertRaises(c.EditorialError):c.validate_writer(w)
    def test_duplicate_json_keys(self):
        with self.assertRaises(c.EditorialError):c.strict_json('{"a":1,"a":2}')
    def test_fenced_json(self):
        self.assertEqual(c.strict_json(chr(96)*3+"json\n"+json.dumps(self.w)+"\n"+chr(96)*3),self.w)
    def test_source_scope_no_real_override(self):
        with self.assertRaises(c.EditorialError):c.assemble(self.e,self.w)
        with patch.object(ai.cf,"api") as call:
            with self.assertRaises(c.EditorialError):ai.call("writer",{},synthetic=False)
            call.assert_not_called()
    def test_missing_relationship_or_grade(self):
        for obj,key in (("relationship","status"),("hadith","grade"),("quran","source_notice")):
            e=copy.deepcopy(self.e);e[obj].pop(key)
            with self.assertRaises(c.EditorialError):c.assemble(e,self.w,synthetic=True)
    def test_critic_pass_is_not_publication(self):
        r=c.validate_critic(c.fixture_critic())
        self.assertEqual(r["status"],"CRITIC_PASS");self.assertFalse(r["publishable"]);self.assertTrue(r["human_review_required"])
    def test_each_critic_failure_rejects(self):
        for key in c.CHECKS:
            r=c.fixture_critic();r["checks"][key]=False
            self.assertEqual(c.validate_critic(r)["status"],"REJECTED")
    def test_critic_nonempty_issues_reject(self):
        for key in c.ISSUES:
            r=c.fixture_critic();r[key]=["fixture"]
            self.assertEqual(c.validate_critic(r)["status"],"REJECTED")
    def test_critic_rewrite_schema_rejected(self):
        r=c.fixture_critic();r["source_text"]="changed"
        with self.assertRaises(c.EditorialError):c.validate_critic(r)
    def test_critic_checks_strict_bool(self):
        r=c.fixture_critic();r["checks"][c.CHECKS[0]]=1
        with self.assertRaises(c.EditorialError):c.validate_critic(r)
    def test_quota_gate(self):
        with patch.dict(os.environ,{},clear=True),patch.object(ai.cf,"api") as call:
            with self.assertRaises(c.EditorialError):ai.write(self.e,synthetic=True)
            call.assert_not_called()
    def test_writer_and_critic_separate_models(self):
        with patch.dict(os.environ,{"FREE_PLAN_CONFIRMED":"true","CLOUDFLARE_API_TOKEN":"fixture"},clear=True),patch.object(ai.cf,"api",side_effect=[{"response":json.dumps(self.w)},{"response":json.dumps(c.fixture_critic())}]) as call:
            w=ai.write(self.e,synthetic=True);d=c.assemble(self.e,w,synthetic=True)
            self.assertEqual(ai.review(self.e,w,d,synthetic=True)["status"],"CRITIC_PASS")
            self.assertEqual(call.call_args_list[0].args[0],"/ai/run/"+ai.WRITER)
            self.assertEqual(call.call_args_list[1].args[0],"/ai/run/"+ai.CRITIC)
class Database(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        for f in ("0001_initial.sql","0002_topic_intelligence.sql"):
            self.db.executescript((ROOT/"db/migrations"/f).read_text())
        self.query=lambda sql,params=None:[dict(r) for r in self.db.execute(sql,params or [])]
        d1.migrate(self.query)
        self.e=c.fixture();self.w=c.fixture_writer();self.d=c.assemble(self.e,self.w,synthetic=True)
    def tearDown(self):self.db.close()
    def test_migration_idempotent(self):d1.migrate(self.query)
    def test_draft_saved_before_review(self):
        id,state=store.save_before_review(self.query,self.e,self.w,self.d)
        self.assertEqual(state,"DRAFT")
        self.assertEqual(self.query("SELECT state,critic_json FROM editorial_drafts"),[{"state":"DRAFT","critic_json":None}])
        store.finish_review(self.query,id,c.validate_critic(c.fixture_critic()))
        self.assertEqual(self.query("SELECT state FROM editorial_drafts"),[{"state":"CRITIC_PASS"}])
        for table in ("posts","reservations","used_ayahs","used_hadiths"):
            self.assertEqual(self.query("SELECT COUNT(*) AS n FROM "+table),[{"n":0}])
    def test_draft_immutable(self):
        id,_=store.save_before_review(self.query,self.e,self.w,self.d)
        with self.assertRaises(sqlite3.IntegrityError):self.query("UPDATE editorial_drafts SET draft_json='{}' WHERE draft_id=?",[id])
    def test_verdict_immutable(self):
        id,_=store.save_before_review(self.query,self.e,self.w,self.d);store.finish_review(self.query,id,c.validate_critic(c.fixture_critic()))
        with self.assertRaises(sqlite3.IntegrityError):self.query("UPDATE editorial_drafts SET state='REJECTED' WHERE draft_id=?",[id])
    def test_reject_public_draft(self):
        d=copy.deepcopy(self.d);d["publishable"]=True
        with self.assertRaises(c.EditorialError):store.save_before_review(self.query,self.e,self.w,d)
class Calibration(unittest.TestCase):
    def test_heldout_false_negative_is_hold(self):
        scores=[{"id":str(i),"label":"similar","split":"train","score":.75} for i in range(3)]+[{"id":"t"+str(i),"label":"similar","split":"test","score":.4} for i in range(6)]
        self.assertEqual(calibration.calibrate(scores)["screening_status"],"HOLD")
        self.assertFalse(calibration.calibrate(scores)["production_calibrated"])
if __name__=="__main__":unittest.main(verbosity=2)

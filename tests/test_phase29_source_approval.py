import sys,unittest,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase29_source_approval as p
class Phase29(unittest.TestCase):
    def test_policy_is_shadow_only(self):
        c=p.settings();self.assertFalse(c["production_admission"]);self.assertFalse(c["source_text_to_ai"])
    def test_remap_and_out_of_scope(self):
        self.assertEqual(p.scope({"ayah_id":"33:5","hadith_provider_id":"58144","topic_id":"iman-09"},p.settings()),"HOLD_PRIOR_REMAP")
        self.assertEqual(p.scope({"ayah_id":"1:1","hadith_provider_id":"1","topic_id":"muamlaat-05"},p.settings()),"HOLD_OUTSIDE_SCOPE")
    def test_both_source_signals_required(self):
        r=p.settings()["topics"]["ibadat-01"]
        self.assertTrue(all(p.signals({"urdu":"نماز"},{"urdu":"نماز"},r).values()))
        self.assertFalse(all(p.signals({"urdu":"نماز"},{"urdu":"کتاب"},r).values()))
        self.assertFalse(p.has_term("بنماز",["نماز"]))
    def test_payload_excludes_source_prose(self):
        q={"urdu":"نماز مخفی متن"};h={"urdu":"نماز دیگر متن"}
        r=p.settings()["topics"]["ibadat-01"];payload=p.payload(r["brief"],p.signals(q,h,r))
        self.assertNotIn(q["urdu"],str(payload));self.assertNotIn(h["urdu"],str(payload))
        self.assertNotIn("qualified_religious_review",payload["messages"][1]["content"])
    def test_model_fail_closed(self):
        checks={k:True for k in p.CHECKS}
        with patch.object(p,"model_json",return_value={"decision":"PASS","checks":checks}):self.assertTrue(p.verdict({}))
        with patch.object(p,"model_json",return_value={"decision":"PASS","checks":{**checks,p.CHECKS[0]:False}}):self.assertFalse(p.verdict({}))
        with patch.object(p,"model_json",return_value={"decision":"APPROVED","checks":checks}):
            with self.assertRaises(p.SmokeError):p.verdict({})
    def test_record_never_production_approval(self):
        captured=[]
        def query(sql,params):
            if sql.startswith("INSERT"):
                self.assertEqual(params[1],p.STAGE)
                captured.append({"outcome":params[2],"detail":params[3]})
                return []
            return captured
        p.save(query,"fixture","EDITORIAL_SHADOW_PASS",{})
        d=json.loads(captured[0]["detail"]);self.assertFalse(d["production_eligible"]);self.assertFalse(d["qualified_religious_review"])
if __name__=="__main__":unittest.main()

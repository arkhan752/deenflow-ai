import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase18_daily_screen as p
class DailyScreen(unittest.TestCase):
    def test_history_complete(self):
        with self.assertRaises(p.SmokeError):p.compare([1]*1024,[],[{"post_id":"a"}],.658876,.82)
    def test_duplicate(self):
        r={"post_id":"a","embedding_model":p.MODELS["embedding"],"embedding_json":json.dumps([1]*1024)}
        self.assertEqual(p.compare([1]*1024,[r],[{"post_id":"a"}],.658876,.82)[0]["decision"],"REJECT")
    def test_model_mismatch(self):
        r={"post_id":"a","embedding_model":"unknown","embedding_json":json.dumps([1]*1024)}
        with self.assertRaises(p.SmokeError):p.compare([1]*1024,[r],[{"post_id":"a"}],.658876,.82)
    def test_existing_pass_skips_without_ai_or_history_read(self):
        def query(sql,params):
            if "PHASE18_SEMANTIC_CALIBRATION" in sql:
                cfg=json.loads((p.ROOT/"config/topic_engine_config.json").read_text())["similarity"]["supervised_policy"]
                report={"supervised_benchmark":"PASS","benchmark_sha256":cfg["benchmark_sha256"],"model":p.MODELS["embedding"],"review_threshold":cfg["review_threshold"],"hard_threshold":cfg["hard_reject"],"duplicate_misses":0,"distinct_hard_rejects":0,"production_autonomous_calibrated":False}
                return [{"detail":json.dumps(report)}]
            if "PHASE14_PRIVATE_GENERATION" in sql:return [{"detail":json.dumps(draft)}]
            if "PHASE15_CRITIC" in sql or "PHASE15_RENDER" in sql:return [{"detail":json.dumps({"draft_sha256":digest})}]
            if "SELECT outcome FROM execution_logs" in sql:return [{"outcome":"STARTED"},{"outcome":"SCREEN_PASS"}]
            self.fail("Unexpected database operation")
        draft={"topic_id":"iman-04","writer":{"title":"test","introduction":"test","understanding":"test","caption":"test","actions":["test"],"cta":"test","alt_text":[],"hashtags":[]}}
        digest=p.sha(p.canonical(draft).encode())
        from unittest.mock import patch
        with patch.object(p,"full_prose",return_value="test"):
            p.run(query,"2026-12-07",lambda *args:self.fail("No inference on existing pass"))
    def test_missing_critic_records_screen_hold_with_labelled_reason(self):
        inserts=[]
        def query(sql,params=None):
            if "PHASE18_SEMANTIC_CALIBRATION" in sql:
                cfg=json.loads((p.ROOT/"config/topic_engine_config.json").read_text())["similarity"]["supervised_policy"]
                report={"supervised_benchmark":"PASS","benchmark_sha256":cfg["benchmark_sha256"],"model":p.MODELS["embedding"],"review_threshold":cfg["review_threshold"],"hard_threshold":cfg["hard_reject"],"duplicate_misses":0,"distinct_hard_rejects":0,"production_autonomous_calibrated":False}
                return [{"detail":json.dumps(report)}]
            if "PHASE14_PRIVATE_GENERATION" in sql:return [{"stage":"PHASE14_PRIVATE_GENERATION","detail":json.dumps(draft)}]
            if "PHASE15_CRITIC" in sql:return []
            if "INSERT INTO execution_logs" in sql and "SCREEN_HOLD" in sql:
                inserts.append(params);return [{"run_id":params[0]}]
            self.fail("Unexpected database operation: "+sql)
        draft={"topic_id":"iman-04","writer":{"title":"test","introduction":"test","understanding":"test","caption":"test","actions":["test"],"cta":"test","alt_text":[],"hashtags":[]}}
        from unittest.mock import patch
        with patch.object(p,"full_prose",return_value="test"):
            with self.assertRaisesRegex(p.SmokeError,"MISSING_OR_AMBIGUOUS_CRITIC"):
                p.run(query,"2026-12-07",lambda *args:self.fail("No inference without critic evidence"))
        self.assertEqual(len(inserts),1)
        self.assertEqual(json.loads(inserts[0][2])["reason"],"MISSING_OR_AMBIGUOUS_CRITIC")
        self.assertEqual(json.loads(inserts[0][2])["date"],"2026-12-07")
    def test_entry_business_hold_exits_zero_unexpected_error_exits_one(self):
        from unittest.mock import patch
        with patch.object(p,"main",side_effect=p.SmokeError("MISSING_OR_AMBIGUOUS_CRITIC")):
            self.assertEqual(p.entry(),0)
        with patch.object(p,"main",side_effect=RuntimeError("database unreachable")):
            self.assertEqual(p.entry(),1)
        with patch.object(p,"main",return_value=None):
            self.assertEqual(p.entry(),0)
    def test_automated_events_skip_when_phase15_not_rendered_yet(self):
        from unittest.mock import patch
        for event_name in ("schedule","push","workflow_run"):
            with self.subTest(event_name=event_name):
                with patch.dict("os.environ",{"GITHUB_EVENT_NAME":event_name},clear=False), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",return_value=[]), \
                     patch.object(p,"build",side_effect=lambda *a:self.fail("Should skip before quota check")), \
                     patch.object(p,"run",side_effect=lambda *a:self.fail("Should not fail on "+event_name+" before Phase 15 renders")):
                    p.main()
    def test_workflow_dispatch_does_not_skip_when_phase15_missing(self):
        from unittest.mock import patch
        with patch.dict("os.environ",{"GITHUB_EVENT_NAME":"workflow_dispatch"},clear=False), \
             patch.object(p,"secret",return_value="tok"), \
             patch.object(p,"find_db",return_value="db-id"), \
             patch.object(p,"remote",return_value=[]), \
             patch.object(p,"build",return_value=lambda *a:None), \
             patch.object(p,"run",side_effect=p.SmokeError("MISSING_OR_AMBIGUOUS_CRITIC")):
            with self.assertRaisesRegex(p.SmokeError,"MISSING_OR_AMBIGUOUS_CRITIC"):
                p.main()
if __name__=="__main__":unittest.main()

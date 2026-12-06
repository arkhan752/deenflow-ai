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
if __name__=="__main__":unittest.main()

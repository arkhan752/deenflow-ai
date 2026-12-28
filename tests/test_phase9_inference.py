"""Test admission before invocation; no external AI requests."""
import datetime as dt, sqlite3, sys, unittest
from pathlib import Path
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase9_inference import run_admitted,MODELS,budgeted_invoker
from phase9_daily import SmokeError
class InferenceTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        self.db.executescript((ROOT/"db/migrations/0001_initial.sql").read_text())
        self.query=lambda sql,params=None:[dict(r) for r in self.db.execute(sql,params or [])]
        now=dt.datetime(2026,12,4,13,17,tzinfo=dt.timezone.utc)
        self.admission=dict(ticket="fixture",post_date="2026-12-05",role="writer",utc_day="2026-12-04",upper_neurons=100,remaining_neurons=1000,confirmed_at=now,now=now,free_confirmed=True)
        self.invoke=Mock(return_value={"fixture":True})
    def tearDown(self):self.db.close()
    def run_call(self,**overrides):
        args=dict(model=MODELS["writer"],payload={},admission=self.admission)
        args.update(overrides)
        return run_admitted(self.query,self.invoke,**args)
    def test_admission_before_call_and_no_replay(self):
        def check(model,payload):
            self.assertEqual(self.db.execute("SELECT COUNT(*) FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION'").fetchone()[0],1)
            return {"fixture":True}
        self.invoke.side_effect=check
        self.assertEqual(self.run_call(),{"fixture":True})
        with self.assertRaises(SmokeError):self.run_call()
        self.invoke.assert_called_once()
    def test_denial_classification_does_not_replay(self):
        self.run_call()
        with self.assertRaisesRegex(SmokeError,"ticket already consumed"):
            self.run_call()
        with self.assertRaisesRegex(SmokeError,"role limit"):
            self.run_call(admission={**self.admission,"ticket":"other"})
        with self.assertRaisesRegex(SmokeError,"UTC quota"):
            self.run_call(admission={**self.admission,"ticket":"later","post_date":"2026-12-06","remaining_neurons":150})
        self.invoke.assert_called_once()

    def test_wrong_model_and_no_quota_never_invoke(self):
        with self.assertRaises(SmokeError):self.run_call(model=MODELS["image"])
        with self.assertRaises(SmokeError):self.run_call(admission={**self.admission,"remaining_neurons":0})
        self.invoke.assert_not_called()
    def test_failed_request_consumes_ticket(self):
        self.invoke.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError):self.run_call()
        with self.assertRaises(SmokeError):self.run_call()
        self.invoke.assert_called_once()
    def test_shared_adapter_admits_and_blocks_second_writer(self):
        now=self.admission["now"]
        b=budgeted_invoker(self.query,self.invoke,post_date="2026-12-05",quota_snapshot=lambda:{"free_confirmed":True,"remaining_neurons":1000,"confirmed_at":now},upper_bound=lambda m,p:100,clock=lambda:now)
        self.assertEqual(b("writer",MODELS["writer"],{}),{"fixture":True})
        with self.assertRaises(SmokeError):b("writer",MODELS["writer"],{})
        self.invoke.assert_called_once()
    def test_unknown_quota_blocks_shared_adapter(self):
        b=budgeted_invoker(self.query,self.invoke,post_date="2026-12-05",quota_snapshot=lambda:None,upper_bound=lambda m,p:100)
        with self.assertRaises(SmokeError):b("image",MODELS["image"],{})
        self.invoke.assert_not_called()
if __name__=="__main__":unittest.main()

"""Test admission before invocation; no external AI requests."""
import datetime as dt, sqlite3, sys, unittest
from pathlib import Path
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase9_inference import run_admitted,MODELS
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
    def test_wrong_model_and_no_quota_never_invoke(self):
        with self.assertRaises(SmokeError):self.run_call(model=MODELS["image"])
        with self.assertRaises(SmokeError):self.run_call(admission={**self.admission,"remaining_neurons":0})
        self.invoke.assert_not_called()
    def test_failed_request_consumes_ticket(self):
        self.invoke.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError):self.run_call()
        with self.assertRaises(SmokeError):self.run_call()
        self.invoke.assert_called_once()
if __name__=="__main__":unittest.main()

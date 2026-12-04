import datetime as dt,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase9_live_budget import estimate,snapshot,MODELS,SmokeError
class LiveBudget(unittest.TestCase):
    def test_bounds(self):
        for role in ("writer","critic"):
            self.assertGreaterEqual(estimate(MODELS[role],{"messages":[{"role":"user","content":"test"}],"max_tokens":100,"stream":False}),100)
        self.assertEqual(estimate(MODELS["image"],{"prompt":"test","steps":4}),1000)
        self.assertEqual(estimate(MODELS["embedding"],{"text":["test"]}),100)
    def test_reject_extra_parameters(self):
        for model,payload in [(MODELS["image"],{"prompt":"test","steps":5}),(MODELS["embedding"],{"text":["x"]*9}),(MODELS["writer"],{"messages":[],"max_tokens":99999,"stream":False}),("unapproved",{})]:
            with self.assertRaises(SmokeError):estimate(model,payload)
    def test_headroom_and_plan(self):
        now=dt.datetime.now(dt.timezone.utc)
        row={"checked_at":now,"utc_day":now.date().isoformat(),"measured_neurons":173}
        with patch.dict(os.environ,{"FREE_PLAN_CONFIRMED":"true"}):
            self.assertEqual(snapshot(lambda:row)["remaining_neurons"],7327)
            self.assertEqual(snapshot(lambda:{**row,"measured_neurons":6000})["remaining_neurons"],1500)
            self.assertEqual(snapshot(lambda:{**row,"measured_neurons":7500})["remaining_neurons"],0)
            with self.assertRaises(SmokeError):snapshot(lambda:{**row,"checked_at":now-dt.timedelta(minutes=2)})
        with patch.dict(os.environ,{"FREE_PLAN_CONFIRMED":"false"}):
            with self.assertRaises(SmokeError):snapshot(lambda:row)
if __name__=="__main__":unittest.main()

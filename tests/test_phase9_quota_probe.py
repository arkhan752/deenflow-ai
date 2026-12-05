import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase9_quota_probe import parse_usage,usage_with_range,SmokeError
import datetime as dt
def payload(rows):
    return {"data":{"viewer":{"accounts":[{"aiInferenceAdaptiveGroups":rows}]}}}
class QuotaProbe(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(parse_usage(payload([{"sum":{"totalNeurons":3.1}},{"sum":{"totalNeurons":9}}])),13)
    def test_empty_day_uses_nonempty_two_day_total(self):
        calls=[]
        def req(q,v):
            calls.append(v)
            return payload([]) if len(calls)==1 else payload([{"sum":{"totalNeurons":795.3}}])
        self.assertEqual(usage_with_range(req,"account",dt.date(2026,12,5)),(796,"CURRENT_AND_PREVIOUS_UTC_DAY"))
        self.assertEqual(calls[1]["start"],"2026-12-04")
        self.assertEqual(calls[1]["end"],"2026-12-05")
    def test_empty_range_or_permissions_fail_closed(self):
        for response in (payload([]),{"errors":[{"message":"permission denied"}]}):
            with self.assertRaises(SmokeError):usage_with_range(lambda *a:response,"account",dt.date(2026,12,5))
    def test_incomplete(self):
        for value in [payload([]),payload([{"sum":{"totalNeurons":-1}}]),payload([{"sum":{"totalNeurons":True}}]),{"errors":[{}]},payload([{"sum":{"totalNeurons":1}}]*100)]:
            with self.assertRaises(SmokeError):parse_usage(value)
if __name__=="__main__":unittest.main()

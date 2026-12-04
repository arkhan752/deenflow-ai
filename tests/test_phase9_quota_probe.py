import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase9_quota_probe import parse_usage,SmokeError
def payload(rows):
    return {"data":{"viewer":{"accounts":[{"aiInferenceAdaptiveGroups":rows}]}}}
class QuotaProbe(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(parse_usage(payload([{"sum":{"totalNeurons":3.1}},{"sum":{"totalNeurons":9}}])),13)
    def test_incomplete(self):
        for value in [payload([]),payload([{"sum":{"totalNeurons":-1}}]),payload([{"sum":{"totalNeurons":True}}]),{"errors":[{}]},payload([{"sum":{"totalNeurons":1}}]*100)]:
            with self.assertRaises(SmokeError):parse_usage(value)
if __name__=="__main__":unittest.main()

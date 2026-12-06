import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase24_semantic_holdout as p
class Holdout(unittest.TestCase):
    def test_dataset_frozen_and_disjoint(self):
        d=p.dataset()
        self.assertEqual(len(d["pairs"]),24)
        self.assertEqual(d["review_threshold"],.658876)
    def test_partial_cannot_certify(self):
        r=p.summarize([])
        self.assertEqual(r["result"],"INCOMPLETE")
        self.assertFalse(r["production_autonomous_calibrated"])
    def test_complete_no_false_attestation(self):
        rows=[{"id":x["id"],"label":x["label"],"decision":{"similar":"HOLD","distinct":"PASS","exact":"REJECT","related":"HOLD"}[x["label"]]} for x in p.dataset()["pairs"]]
        r=p.summarize(rows)
        self.assertEqual(r["result"],"PASS")
        self.assertFalse(r["independent_human_review"])
        self.assertFalse(r["production_autonomous_calibrated"])
        rows[0]["decision"]="PASS"
        self.assertEqual(p.summarize(rows)["result"],"HOLD")
if __name__=="__main__":unittest.main()

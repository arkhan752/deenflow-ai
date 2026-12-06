import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase24_holdout as p
class Holdout(unittest.TestCase):
    def test_disjoint_and_coverage(self):
        _,rows=p.load()
        self.assertEqual(len(rows),24)
        self.assertEqual(sorted(p.ORDER),list(range(24)))
        self.assertEqual(p.summarize([])["holdout_result"],"INCOMPLETE")
    def test_complete_pass_is_not_independent_certification(self):
        _,pairs=p.load()
        rows=[{"id":r["id"],"label":r["label"],"decision":{"similar":"HOLD","exact":"REJECT","distinct":"PASS","related":"HOLD"}[r["label"]]} for r in pairs]
        report=p.summarize(rows)
        self.assertEqual(report["holdout_result"],"PASS")
        self.assertFalse(report["independent_dataset_review"])
        self.assertFalse(report["production_autonomous_calibrated"])
        rows[0]["decision"]="PASS"
        self.assertEqual(p.summarize(rows)["holdout_result"],"HOLD")
    def test_partial_pass_not_certified(self):
        self.assertEqual(p.summarize([{"id":"a","label":"exact","decision":"REJECT"}])["holdout_result"],"INCOMPLETE")
if __name__=="__main__":unittest.main()

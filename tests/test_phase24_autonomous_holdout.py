import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase24_autonomous_holdout import dataset,evaluate
class FixedHoldout(unittest.TestCase):
    def test_dataset_coverage(self):
        d=dataset()
        self.assertEqual(len(d["pairs"]),24)
        self.assertEqual(d["review_threshold"],.658876)
        self.assertEqual(d["hard_threshold"],.82)
    def test_safe_classification(self):
        d=dataset();vectors=[]
        for p in d["pairs"]:
            vectors.extend(([1,0],[0,1] if p["label"]=="distinct" else [1,0]))
        r=evaluate(d,vectors)
        self.assertEqual(r["technical_holdout"],"PASS")
        self.assertEqual(r["exact_copy_rejects"],4)
        self.assertFalse(r["independent_dataset_review"])
        self.assertFalse(r["production_autonomous_calibrated"])
    def test_missed_duplicates_fail(self):
        d=dataset();vectors=[]
        for p in d["pairs"]:
            vectors.extend(([1,0],[0,1]))
        r=evaluate(d,vectors)
        self.assertEqual(r["technical_holdout"],"HOLD")
        self.assertEqual(r["duplicate_misses"],12)
if __name__=="__main__":unittest.main()

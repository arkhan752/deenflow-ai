import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"topics"))
from supervised_semantic import classify,assess
class Calibration(unittest.TestCase):
    def test_three_way(self):
        self.assertEqual(classify(.6,.65,.82),"PASS")
        self.assertEqual(classify(.73,.65,.82),"HOLD")
        self.assertEqual(classify(.83,.65,.82),"REJECT")
        self.assertEqual(classify(.1,.65,.82,True),"REJECT")
    def test_dataset_disjoint(self):
        pairs=json.loads((ROOT/"data/topics/phase18_semantic_benchmark.json").read_text())["pairs"]
        a={r[k] for r in pairs if r["split"]=="train" for k in ("a","b")}
        b={r[k] for r in pairs if r["split"]=="test" for k in ("a","b")}
        self.assertFalse(a&b)
        self.assertEqual(len(pairs),24)
    def test_missing_duplicates_cannot_pass(self):
        policy=json.loads((ROOT/"config/phase18_semantic_policy.json").read_text())
        pairs=json.loads((ROOT/"data/topics/phase18_semantic_benchmark.json").read_text())["pairs"]
        vectors=[]
        for r in pairs:
            vectors.extend(([1,0],[1,0] if r["split"]=="train" else [0,1]))
        report=assess(pairs,vectors,policy)
        self.assertGreater(report["duplicate_misses"],0)
        self.assertEqual(report["supervised_benchmark"],"HOLD")
        self.assertFalse(report["production_autonomous_calibrated"])
if __name__=="__main__":unittest.main()

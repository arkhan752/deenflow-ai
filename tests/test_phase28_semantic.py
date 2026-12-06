import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase28_semantic as p
class Semantic28(unittest.TestCase):
    def test_frozen_dataset(self):
        data,cfg,version,ds=p.load()
        self.assertEqual(len(data["pairs"]),100)
        self.assertEqual(len(version),64);self.assertEqual(len(ds),64)
        self.assertEqual(sum(x["split"]=="holdout" for x in data["pairs"]),60)
    def test_training_only(self):
        pairs=[{"id":"x","split":"holdout","label":"similar","a":"ek baat","b":"do baat"}]
        with self.assertRaises(Exception):p.train([{"id":"x","score":.7}],pairs,p.load()[1])
    def test_metrics_duplicate_and_exact(self):
        pairs=[{"id":"a","label":"exact","a":"asal baat","b":"asal baat"},{"id":"b","label":"similar","a":"ek misal","b":"do misal"},{"id":"c","label":"distinct","a":"safai","b":"kitab"}]
        m=p.metrics([{"id":"a","score":.1},{"id":"b","score":.3},{"id":"c","score":.2}],pairs,.6,.82)
        self.assertEqual(m["duplicate_misses"],1)
        self.assertEqual(m["exact_rejects"],1)
        self.assertEqual(m["distinct_pass_rate"],1)
    def test_fails_unknown_score(self):
        with self.assertRaises(Exception):p.metrics([{"id":"a","score":float("nan")}],[{"id":"a","label":"exact","a":"x","b":"x"}],.6,.82)
    def test_frozen_threshold_never_relaxes(self):
        pairs=[{"id":"a","split":"train","label":"similar","a":"ek misal","b":"do misal"},{"id":"b","split":"train","label":"distinct","a":"safai","b":"kitab"}]
        f=p.train([{"id":"a","score":.57},{"id":"b","score":.3}],pairs,p.load()[1])
        self.assertEqual(f["status"],"FROZEN");self.assertLessEqual(f["review_threshold"],.57)
    def test_budget_zero_no_inference(self):
        self.assertEqual(p.batches(lambda *a:[],[{"id":"a","a":"x","b":"y"}],"train","a"*64,0,lambda *a:self.fail("AI call"),4),([],0))
if __name__=="__main__":unittest.main()

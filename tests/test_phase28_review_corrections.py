import copy,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase28_semantic import load
from phase28_readiness import qa
from phase28_review_remediation import verify
from phase28_review import read
class ReviewCorrections(unittest.TestCase):
    def test_exact_review_remediation(self):
        data,cfg,_,ds=load()
        result=verify(data,cfg)
        self.assertEqual(result["corrected_dataset_sha256"],ds)
        self.assertEqual(result["original_approved_pairs"],95)
        self.assertEqual(result["recommended_corrections_applied"],5)
        self.assertEqual(result["unchanged_text_pairs"],100)
        self.assertEqual(qa(data)["pairs_checked"],100)
        self.assertFalse(read(lambda *args:[],data,ds))
    def test_reject_unreviewed_text_changes(self):
        data,cfg,_,_=load()
        data=copy.deepcopy(data);data["pairs"][0]["a"]+=" extra"
        with self.assertRaises(Exception):verify(data,cfg)
    def test_reject_unapplied_correction(self):
        data,cfg,_,_=load()
        data=copy.deepcopy(data)
        next(p for p in data["pairs"] if p["id"]=="P28-similar-21")["label"]="similar"
        with self.assertRaises(Exception):verify(data,cfg)
if __name__=="__main__":unittest.main()

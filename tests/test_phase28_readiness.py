import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase28_readiness import qa,stored_replay
from phase28_semantic import load
class Readiness(unittest.TestCase):
    def test_qa(self):
        self.assertEqual(qa(load()[0])["pairs_checked"],100)
    def test_reverse_pair_rejected(self):
        with self.assertRaises(Exception):qa({"pairs":[{"id":"a","a":"first","b":"second"},{"id":"b","a":"second","b":"first"}]})
    def test_reused_text_rejected(self):
        with self.assertRaises(Exception):qa({"pairs":[{"id":"a","a":"first","b":"second"},{"id":"b","a":"first","b":"third"}]})
if __name__=="__main__":unittest.main()

import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase16_semantic as p
class Semantic(unittest.TestCase):
    def test_screening_scope(self):
        pairs=[{"id":str(i),"split":"train" if i<3 else "test","label":"similar" if i<4 else "distinct"} for i in range(5)]
        vec=[[1,0],[1,0]]*4+[[1,0],[0,1]]
        r=p.evaluate(pairs,vec)
        self.assertEqual(r["screening_status"],"PASS")
        self.assertFalse(r["production_calibrated"])
        self.assertLessEqual(r["review_threshold"],.675509)
        vec[7]=[0,1]
        self.assertEqual(p.evaluate(pairs,vec)["screening_status"],"HOLD")
    def test_embedding_shape(self):
        with self.assertRaises(p.SmokeError):p.validate_vectors({"data":[[1]]},1)
        self.assertEqual(len(p.validate_vectors({"data":[[1.0]*1024]},1)[0]),1024)
if __name__=="__main__":unittest.main()
